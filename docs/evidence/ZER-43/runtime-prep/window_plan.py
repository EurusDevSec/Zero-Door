"""Predeclared F-clock anchor for future ZER-43 runs; never reclassifies older receipts.

Freeze this rule and its constants before publishing a command. The real executor
timestamps select windows, never latency/error values or an expected verdict.
"""
from datetime import datetime
import math

RULE = 'zd-l7-window/1'


def resolve(plan, observation):
    if plan.get('rule') != RULE:
        raise ValueError('WINDOW_RULE_NOT_PREREGISTERED')
    start = plan.get('baseline_start')
    if type(start) not in (int, float) or not math.isfinite(start):
        raise ValueError('BASELINE_START_INVALID')
    times = []
    for key in ('startedAt', 'finishedAt'):
        text = observation.get(key)
        if not isinstance(text, str) or not text.endswith('Z'):
            raise ValueError('EXECUTOR_UTC_REQUIRED')
        times.append(datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp())
    began, ended = times
    if not start + 60 <= began <= start + 90:
        raise ValueError('DELIVERY_DELAY_OUTSIDE_PREREGISTERED_30S')
    if not 0 < ended - began <= 31:
        raise ValueError('EXECUTOR_DURATION_OUTSIDE_31S')
    # Five-second outward rounding accommodates scrape cadence and clock uncertainty.
    load_start = math.floor(began / 5) * 5
    load_end = math.ceil(ended / 5) * 5 + 5
    if load_start - 60 < start:
        raise ValueError('BASELINE_NOT_FULLY_OBSERVED')
    return {'baseline': {'start': load_start - 60, 'end': load_start},
            'load': {'start': load_start, 'end': load_end},
            'recovery': {'start': load_end, 'end': load_end + 120}}
