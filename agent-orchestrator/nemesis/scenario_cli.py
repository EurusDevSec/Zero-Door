"""Compose a scenario with the model, or run a composed one. Default is PLAN_ONLY.

compose needs the provider key and never touches the lab; run needs the lab and
never touches the provider. Output files are created once and never overwritten.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import signal

from event_pipeline.contract import new_id
from event_pipeline.llm import Adapter, HttpxTransport, Limits, RunBudget
from nemesis import scenario
from nemesis.command_guard import CommandGuard, read_key
from nemesis.session import PURPOSE
from nemesis.session_cli import KafkaExecutor, read_json


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


async def compose(args, transport=None):
    earlier = [scenario.sequence(scenario.scenario_valid(read_json(p))["steps"]) for p in args.earlier]
    context = dict(run_id=new_id("run"), trial_id=new_id("trl"), group="B2", incident_id=new_id("inc"),
                   method_version=scenario.VERSION, config_ref="sha256:" + scenario.digest(scenario.INSTRUCTIONS))
    budget = RunBudget(context["run_id"], max_calls=1, max_reserved_tokens=30_000, max_estimated_usd=.005, duration_s=60)
    adapter = Adapter(transport or HttpxTransport(os.environ.get("OPENAI_API_KEY", "")), budget,
                      limits=Limits(attempts=1, timeout_s=20, deadline_s=25, retry_delay_s=0, max_output_tokens=512))
    result = await scenario.compose(adapter, context, args.goal, earlier)
    write_new(args.output + ".trace.json", dict(result, trace=adapter.events, budget=budget.summary()))
    if result["scenario"]:
        write_new(args.output, result["scenario"])
    print(json.dumps({"goal": args.goal, "problems": result["problems"], "change": result["change"], "steps": result["steps"]}))
    return 0 if result["scenario"] else 1


async def run(args):
    guard = CommandGuard.from_env()
    guard.authorize("Bearer " + read_key(os.environ.get("ZD_OPERATOR_TOKEN_FILE", ""), "operator")["secret"])
    raw = scenario.scenario_valid(read_json(args.scenario))
    execute = KafkaExecutor(guard, guard.signer(), guard.ledger(), os.environ.get("KAFKA_BOOTSTRAP_SERVERS",
                            "kafka.zero-door.svc.cluster.local:9092"), blocked=True)
    output = Path(args.output)
    output.mkdir()      # one directory per run; an existing one is never replayed
    async def observe():
        return read_json(args.observation)
    with (output / "events.jsonl").open("x", encoding="utf-8") as stream:
        def sink(item):
            stream.write(json.dumps(item, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        for name in (signal.SIGINT, signal.SIGTERM):
            signal.signal(name, lambda *_: execute.request_stop())
        receipt = await scenario.run(raw, guard=guard, execute=execute, observe=observe, sink=sink,
                                     stopping=execute.stop_requested.is_set)
    write_new(output / "receipt.json", receipt)
    print(json.dumps({k: receipt[k] for k in ("goal", "stop_reason", "completed_steps")}))
    return 0 if receipt["stop_reason"] == "COMPLETE" else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    one = sub.add_parser("compose")
    one.add_argument("--goal", required=True, choices=sorted(scenario.GOALS))
    one.add_argument("--earlier", nargs="*", default=[])
    one.add_argument("--output", required=True)
    two = sub.add_parser("run")
    for name in ("--scenario", "--observation", "--output"):
        two.add_argument(name, required=True)
    args = parser.parse_args(argv)
    if args.action is None:
        print(json.dumps({"status": "PLAN_ONLY", "purpose": PURPOSE, "provider_calls": 0, "executor_dispatches": 0}))
        return 0
    try:
        return asyncio.run(compose(args) if args.action == "compose" else run(args))
    except Exception as error:
        print(json.dumps({"status": "FAILED_OR_UNKNOWN", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
