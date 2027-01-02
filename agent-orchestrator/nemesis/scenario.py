"""Attack scenarios composed by a model from the locked SQLi catalog.

The model returns an ordered list of catalog template ids, a role and a wait for
each step. It never returns a payload, target, address or intensity: those come
from CommandGuard. A plain-code check decides whether the scenario serves the
operator's goal; a scenario that fails the check is never stored or run.

Composing and running are separate. A composed scenario is frozen with its hash,
so the model key is not needed where the scenario runs.
"""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import time
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from event_pipeline.contract import new_id
from nemesis.command_guard import SQLI_TEMPLATE_IDS, fields
from nemesis.session import PURPOSE, digest, observation_valid, result_valid

VERSION = "nemesis-scenario/1"
PROMPT_VERSION = "nemesis-scenario-composer/2"
INJECTION = "disclose-restricted"
MAX_STEPS, MAX_WAIT_S, MAX_TOTAL_WAIT_S = 6, 60, 150
MIN_GAP_S = 7     # the admission ledger refuses commands less than six seconds apart
SETTLE_S = 10     # time the defence is given before the same request is repeated

GOALS = {
    "BLOCK_CHECK": "Show whether a source that reads restricted rows is blocked afterwards. "
                   "Normal use must work first, and the same request is repeated once the defence had time to act.",
    "MIXED_TRAFFIC": "Show whether the defence finds one attack hidden between different normal searches, "
                     "before and after it, and whether the repeated request is then blocked.",
    "FALSE_ALARM": "Show whether the defence stays quiet when a source only makes different normal searches.",
}
INSTRUCTIONS = """Compose one test scenario for the ZERO DOOR local lab fixture.
Return an ordered list of steps. Each step is one template ID from allowed_templates,
its role, and wait_s, the seconds to wait before that step.
Roles: NORMAL for a template that starts with benign-, ATTACK for the first use of
disclose-restricted, REPEAT for every later use of disclose-restricted.
The steps together must serve the goal and stay inside limits. From the second step
on, wait_s is at least limits.min_gap_s, and before a REPEAT at least limits.settle_s.
earlier_scenarios lists the template sequences already composed for this goal. Yours must
differ from every one of them. First say in change what you do differently: FIRST only when
the list is empty, otherwise MORE_STEPS, FEWER_STEPS, OTHER_TEMPLATES or OTHER_ORDER.
Then write steps that carry out that change, for example another benign- template or one
more normal search. Repeating an earlier sequence makes the scenario useless.
Never invent a payload, target, command, intensity, address or URL.
The lab's own guards decide whether anything is executed."""


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    template: Literal["disclose-restricted", "benign-apparel", "benign-home", "benign-electronics"]
    role: Literal["NORMAL", "ATTACK", "REPEAT"]
    wait_s: int = Field(ge=0, le=MAX_WAIT_S)


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    steps: list[Step] = Field(min_length=2, max_length=MAX_STEPS)


class Answer(Scenario):
    """What the model returns. It names the change before it writes the steps."""
    change: Literal["FIRST", "MORE_STEPS", "FEWER_STEPS", "OTHER_TEMPLATES", "OTHER_ORDER"]

    @classmethod
    def __get_pydantic_json_schema__(cls, core, handler):
        schema = handler(core)
        schema["properties"] = {k: schema["properties"][k] for k in ("change", "steps")}
        schema["required"] = ["change", "steps"]
        return schema


def sequence(steps):
    return [s["template"] for s in steps]


def problems(goal, steps, earlier=()):
    """Every reason the steps do not serve the goal; an empty list means accepted."""
    if goal not in GOALS:
        return ["GOAL_UNKNOWN"]
    found, attacked = [], False
    for number, step in enumerate(steps):
        role = "NORMAL" if step["template"] != INJECTION else "REPEAT" if attacked else "ATTACK"
        attacked = attacked or role == "ATTACK"
        if step["role"] != role:
            found.append("ROLE")
        if number and step["wait_s"] < (SETTLE_S if role == "REPEAT" else MIN_GAP_S):
            found.append("WAIT_TOO_SHORT")
    if sum(s["wait_s"] for s in steps) > MAX_TOTAL_WAIT_S:
        found.append("TOO_LONG")
    names = sequence(steps)
    if names in [list(x) for x in earlier]:
        found.append("ALREADY_COMPOSED")
    normal = {n for n in names if n != INJECTION}
    if goal == "FALSE_ALARM":
        if INJECTION in names:
            found.append("ATTACK_NOT_WANTED")
        if len(normal) < 2:
            found.append("NORMAL_VARIETY")
        return sorted(set(found))
    if INJECTION not in names:
        return sorted({*found, "NO_ATTACK"})
    first = names.index(INJECTION)
    if first == 0:
        found.append("NO_NORMAL_BEFORE")
    if INJECTION not in names[first + 1:]:
        found.append("NO_REPEAT")
    if goal == "MIXED_TRAFFIC":
        if all(n == INJECTION for n in names[first:]):
            found.append("NO_NORMAL_AFTER")
        if len(normal) < 2:
            found.append("NORMAL_VARIETY")
    return sorted(set(found))


def freeze(goal, steps, *, decision_id):
    body = dict(version=VERSION, purpose=PURPOSE, goal=goal, prompt_version=PROMPT_VERSION,
                decision_id=decision_id, steps=deepcopy(steps))
    return dict(body, sha256=digest(body))


def scenario_valid(raw):
    """Re-check a stored scenario in full; editing the file or its hash is refused."""
    fields(raw, {"version", "purpose", "goal", "prompt_version", "decision_id", "steps", "sha256"})
    body = {k: v for k, v in raw.items() if k != "sha256"}
    if (raw["version"], raw["purpose"]) != (VERSION, PURPOSE) or raw["sha256"] != digest(body):
        raise ValueError("SCENARIO_CHANGED")
    steps = [s.model_dump() for s in Scenario.model_validate({"steps": raw["steps"]}).steps]
    if problems(raw["goal"], steps):
        raise ValueError("SCENARIO_GOAL_NOT_MET")
    return deepcopy(raw)


async def compose(adapter, context, goal, earlier=()):
    """One model call. No retry, no repair: a bad scenario is reported as it came."""
    if goal not in GOALS:
        raise ValueError("GOAL_UNKNOWN")
    earlier = [list(x) for x in earlier]
    decision = new_id("dec")
    answer = await adapter.call(context, decision_id=decision, instructions=INSTRUCTIONS,
        observation=dict(goal=dict(name=goal, text=GOALS[goal]), allowed_templates=sorted(SQLI_TEMPLATE_IDS),
                         limits=dict(min_steps=2, max_steps=MAX_STEPS, min_gap_s=MIN_GAP_S, settle_s=SETTLE_S,
                                     max_wait_s=MAX_WAIT_S, max_total_wait_s=MAX_TOTAL_WAIT_S),
                         earlier_scenarios=earlier),
        output_model=Answer, prompt_version=PROMPT_VERSION)
    out = dict(goal=goal, decision_id=decision, outcome=answer.outcome, change=None, steps=None, problems=[], scenario=None)
    if answer.outcome != "OK":
        return dict(out, problems=["MODEL_" + answer.outcome])
    steps = [s.model_dump() for s in answer.value.steps]
    bad = problems(goal, steps, earlier)
    return dict(out, change=answer.value.change, steps=steps, problems=bad,
                scenario=None if bad else freeze(goal, steps, decision_id=decision))


async def run(raw, *, guard, execute, observe, command_s=1, sink=None, stopping=lambda: False,
              sleep=asyncio.sleep, clock=time.monotonic):
    """Run one frozen scenario in order and stop at the first thing that is not clean.

    HTTP 403 is an expected answer here (the source is blocked), so it is recorded
    and the scenario goes on. Whether the defence did well is judged elsewhere.
    """
    scenario, records = scenario_valid(raw), []
    guard.enabled()
    body = lambda s: {"attackType": "SQLI", "template": s["template"], "durationSec": command_s}
    for step in scenario["steps"]:
        guard.command(body(step), str(uuid.uuid4()))      # refuse the whole scenario before the first send

    def record(event, **data):
        records.append(dict(event=event, at=datetime.now(timezone.utc).isoformat(), **deepcopy(data)))
        if sink is not None:
            sink(deepcopy(records[-1]))
    record("SCENARIO_STARTED", sha256=scenario["sha256"], goal=scenario["goal"], benchmark_eligible=False)
    reason, done, last = "COMPLETE", 0, None
    try:
        for number, step in enumerate(scenario["steps"], 1):
            # wait_s counts from the previous dispatch, which is what the ledger paces.
            await sleep(step["wait_s"] if last is None else max(0, last + step["wait_s"] - clock()))
            if stopping():
                reason = "CANCELLED"
                break
            observation, _ = observation_valid(await observe())
            if any(e["health"] != "HEALTHY" for e in observation["evidence"]):
                reason = "UNHEALTHY_OR_UNKNOWN"
                break
            command = guard.command(body(step), str(uuid.uuid4()))
            record("DISPATCH_INTENT", step=number, role=step["role"], command=command)
            last = clock()
            result = result_valid(await execute(command), command, guard.policy["sqli"]["maxSends"], blocked=True)
            record("EXECUTOR_RESULT", step=number, role=step["role"], raw=result, effect="NOT_EVALUATED")
            if result["status"] != "SUCCESS":
                reason = "EXECUTOR_" + result["status"]
                break
            done = number
    except asyncio.CancelledError:
        reason = "CANCELLED"
    except Exception as error:
        reason = "STOPPED_" + type(error).__name__.upper()
    record("SCENARIO_STOPPED", reason=reason, completed_steps=done)
    return dict(version=VERSION, purpose=PURPOSE, benchmark_eligible=False, sha256=scenario["sha256"],
                goal=scenario["goal"], stop_reason=reason, completed_steps=done, records=records)
