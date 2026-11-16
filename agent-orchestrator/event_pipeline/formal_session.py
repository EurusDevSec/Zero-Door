"""The locked ZER-53 order and crash-safe, single-trial session state.

This module never calls Docker, a provider, or a fault executor. The native
runner must supply current admission and actual cleanup receipts. Private
schedule contents must not be printed to the BM console.
"""
import hashlib
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from .contract import canonical, new_id, now

PROTOCOL = "c9a6950de02a0d7e33417194da82afef317ee69a3e429e06653cc844b81ecfd8"
ADDENDUM = "935482198bad6fb4e7b05665b48e092d4457f79f4ed479c24fe5473da65fb0a4"
CELLS = tuple((g, c) for g in ("B0", "B1", "B2", "BM") for c in ("C0", "C5"))
PIN_NAMES = frozenset(("source", "dependencies", "images", "profile", "detector", "rules",
                       "guard", "probe", "scorer", "resolver_b1", "resolver_b2", "model",
                       "prompt", "allowlist", "variants", "runbook"))


class Hold(RuntimeError):
    pass


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def trial_timeout(claimed_at, started_at, *, cleanup=False):
    """Attendance/preparation consume the same work cap; cleanup gets at most 300s."""
    remaining = claimed_at + (1200 if cleanup else 900) - started_at
    return max(0, min(300, remaining) if cleanup else remaining)


class Words:
    """SHA256 stream with rejection sampling, cursor retained across shuffles."""
    def __init__(self, seed, domain):
        self.seed, self.domain, self.counter, self.pending = seed, domain, 0, []

    def below(self, n):
        ceiling = (2**32 // n) * n
        while True:
            if not self.pending:
                block = hashlib.sha256(f"{self.seed}:{self.domain}:{self.counter}".encode()).digest()
                self.counter += 1
                self.pending = [int.from_bytes(block[i:i+4], "big") for i in range(0, 32, 4)]
            value = self.pending.pop(0)
            if value < ceiling:
                return value % n


def make_order(seed):
    if not is_digest(seed):
        raise Hold("SCHEDULE_SEED_INVALID")
    result = []
    for block in range(1, 6):
        rng = Words(seed, f"order/{block}")
        for attempt in range(1, 1001):
            cells = list(CELLS)
            for i in range(7, 0, -1):
                j = rng.below(i + 1)
                cells[i], cells[j] = cells[j], cells[i]
            combined = [(r["group"], r["case"]) for r in result] + cells
            if any(a[0] == b[0] for a, b in zip(combined, combined[1:])):
                continue
            if any(a[1] == b[1] == c[1] for a, b, c in zip(combined, combined[1:], combined[2:])):
                continue
            break
        else:
            raise Hold("SCHEDULE_ATTEMPTS_EXHAUSTED")
        offsets = {c: 5 + Words(seed, f"onset/{block}/{c}").below(11) for c in ("C0", "C5")}
        bm = 0
        for group, case in cells:
            bm += group == "BM"
            result.append(dict(index=len(result), block=block, group=group, case=case,
                               onset_s=offsets[case], shuffle_attempts=attempt,
                               bm_unblinded=group == "BM" and bm == 2))
    return result


def write_once(path, raw):
    with Path(path).open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise Hold("SHORT_WRITE")
        stream.flush()
        import os
        os.fsync(stream.fileno())


def seal(directory, *, pins, variants, funding, seed=None):
    """Called once, after readiness, before any formal claim; never overwrite."""
    if set(pins) != PIN_NAMES or not all(is_digest(v) for v in pins.values()):
        raise Hold("PIN_SET_INCOMPLETE")
    if (len(variants) != 5 or any(set(v) != {"seed_sha256", "oracle_sha256", "c0_template"}
            or not all(is_digest(v[k]) for k in ("seed_sha256", "oracle_sha256"))
            or v["c0_template"] not in ("benign-home", "benign-electronics") for v in variants)
            or sum(v["c0_template"] == "benign-home" for v in variants) != 3):
        raise Hold("VARIANT_SET_INVALID")
    if (not isinstance(funding, dict) or funding.get("confirmed") is not True
            or not funding.get("confirmed_by") or not funding.get("confirmed_at")
            or funding.get("max_calls") != 20 or funding.get("max_reserved_tokens") != 300000
            or funding.get("max_estimated_usd") != "0.15"):
        raise Hold("FUNDING_NOT_CONFIRMED")
    seed = seed if seed is not None else secrets.token_hex(32)
    labels_locked_at = now()
    rows = make_order(seed)
    for row in rows:
        row.update(run_id=new_id("run"), trial_id=new_id("trl"), incident_id=new_id("inc"))
    document = dict(version=1, protocol_sha256=PROTOCOL, addendum_sha256=ADDENDUM,
                    pins=pins, variants=variants, funding=funding, seed=seed, trials=rows,
                    labels_locked_at=labels_locked_at, sealed_at=now())
    raw = canonical(document)
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_once(directory / "schedule-H.json", raw)
    write_once(directory / "schedule.sha256", (digest(raw) + "\n").encode())
    with closing(sqlite3.connect(directory / "state.sqlite")) as db:
        db.executescript("""
            CREATE TABLE sessions(id INTEGER PRIMARY KEY, status TEXT NOT NULL, receipt TEXT);
            CREATE TABLE trials(idx INTEGER PRIMARY KEY, session_id INTEGER NOT NULL,
                status TEXT NOT NULL, cleanup TEXT, receipt TEXT, stop_reason TEXT, claimed_at TEXT NOT NULL);
            CREATE TABLE cohort(status TEXT NOT NULL);
            INSERT INTO cohort VALUES('SEALED');
        """)
        db.commit()
    return digest(raw)


class Sessions:
    def __init__(self, directory, expected_sha256, *, clock=time.monotonic):
        self.directory, self.clock = Path(directory), clock
        self.expected = expected_sha256
        self.session_id = self.deadline = None
        self._schedule()

    def _schedule(self):
        raw = (self.directory / "schedule-H.json").read_bytes()
        if digest(raw) != self.expected or not is_digest(self.expected):
            raise Hold("SEALED_SCHEDULE_CHANGED")
        result = json.loads(raw)
        if result.get("protocol_sha256") != PROTOCOL or result.get("addendum_sha256") != ADDENDUM:
            raise Hold("METHOD_CHANGED")
        return result

    @contextmanager
    def transaction(self):
        # URI mode=rw prevents a missing state file silently becoming a new run.
        db = sqlite3.connect((self.directory / "state.sqlite").resolve().as_uri() + "?mode=rw",
                             uri=True, timeout=0.2)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def start(self):
        self._schedule()
        if self.session_id is not None:
            raise Hold("SESSION_ALREADY_STARTED")
        with self.transaction() as db:
            if db.execute("SELECT status FROM cohort").fetchone()[0] != "SEALED":
                raise Hold("COHORT_CLOSED")
            if db.execute("SELECT 1 FROM trials WHERE stop_reason IS NOT NULL").fetchone():
                raise Hold("COHORT_REQUIRES_REVIEW")
            if db.execute("SELECT 1 FROM sessions WHERE status!='CLEAN'").fetchone():
                raise Hold("PREVIOUS_SESSION_UNRESOLVED")
            count = db.execute("SELECT count(*) FROM sessions").fetchone()[0]
            if count >= 8:
                raise Hold("SESSION_LIMIT")
            self.session_id = count + 1
            db.execute("INSERT INTO sessions VALUES(?,'OPEN',NULL)", (self.session_id,))
        self.deadline = self.clock() + 7200
        return self.session_id

    def claim(self, *, admission, current_pins):
        schedule = self._schedule()
        if current_pins != schedule["pins"]:
            raise Hold("SOURCE_OR_CONFIG_DRIFT")
        if self.deadline is None or self.deadline - self.clock() < 1800:
            raise Hold("SESSION_RESERVE")
        if (not isinstance(admission, dict) or admission.get("verified") is not True
                or type(admission.get("at_monotonic")) not in (int, float)
                or not 0 <= self.clock() - admission["at_monotonic"] <= 5
                or admission.get("host_mib", 0) < 2868):
            raise Hold("ADMISSION_NOT_VERIFIED")
        with self.transaction() as db:
            if db.execute("SELECT status FROM cohort").fetchone()[0] != "SEALED":
                raise Hold("COHORT_CLOSED")
            row = db.execute("SELECT status FROM sessions WHERE id=?", (self.session_id,)).fetchone()
            if row != ("OPEN",):
                raise Hold("SESSION_NOT_OPEN")
            if db.execute("SELECT 1 FROM trials WHERE stop_reason IS NOT NULL").fetchone():
                raise Hold("COHORT_REQUIRES_REVIEW")
            previous = db.execute("SELECT idx,status,cleanup,receipt FROM trials ORDER BY idx DESC LIMIT 1").fetchone()
            if previous and previous[1:3] != ("FINISHED", "CLEAN"):
                raise Hold("PREVIOUS_TRIAL_UNRESOLVED")
            if previous:
                try:
                    raw = (self.directory / previous[3]).read_bytes()
                except OSError as error:
                    raise Hold("PREVIOUS_RECEIPT_UNREADABLE") from error
                if digest(raw) != previous[3]:
                    raise Hold("PREVIOUS_RECEIPT_CHANGED")
            index = previous[0] + 1 if previous else 0
            if index == 40:
                return None
            claimed_at = now()
            claimed_monotonic = self.clock()
            db.execute("INSERT INTO trials VALUES(?,?,'CLAIMED',NULL,NULL,NULL,?)", (index, self.session_id, claimed_at))
        # Commit before handing the runner the request parameters.
        return dict(schedule["trials"][index], claimed_at=claimed_at, claimed_monotonic=claimed_monotonic)

    def bind_profile(self, observed):
        """Lock the actual shared spec/image identities before the first request."""
        raw = canonical(observed)
        path = self.directory / "runtime-profile.json"
        with self.transaction() as db:
            if path.exists():
                if path.read_bytes() != raw:
                    raise Hold("RUNTIME_PROFILE_DRIFT")
            else:
                if db.execute("SELECT 1 FROM trials").fetchone():
                    raise Hold("RUNTIME_PROFILE_NOT_LOCKED")
                write_once(path, raw)
        return digest(raw)

    def finish(self, index, receipt, *, cleanup):
        raw = Path(receipt).read_bytes()
        proof = json.loads(raw)
        trial = self._schedule()["trials"][index]
        if any(proof.get(k) != trial[k] for k in ("run_id", "trial_id")):
            raise Hold("RECEIPT_SCOPE_MISMATCH")
        if cleanup not in ("CLEAN", "UNKNOWN") or proof.get("cleanup") != cleanup:
            raise Hold("CLEANUP_RECEIPT_MISMATCH")
        stop = proof.get("session_stop")
        if stop is not None and (not isinstance(stop, str) or not stop):
            raise Hold("INVALID_STOP_REASON")
        if proof.get("capture_status") != "COMPLETE":
            stop = stop or "CAPTURE_INCOMPLETE"
        if proof.get("budget_status") not in (("VERIFIED", "NOT_USED") if trial["group"] == "B2"
                                               else ("NOT_APPLICABLE",)):
            stop = stop or "BUDGET_UNVERIFIED"
        # The proof is immutable and self-contained even if its source path changes.
        name = digest(raw)
        target = self.directory / name
        if target.exists():
            if target.read_bytes() != raw:
                raise Hold("RECEIPT_COLLISION")
        else:
            write_once(target, raw)
        with self.transaction() as db:
            row = db.execute("SELECT session_id,status FROM trials WHERE idx=?", (index,)).fetchone()
            if row != (self.session_id, "CLAIMED"):
                raise Hold("TRIAL_NOT_OWNED_OR_ALREADY_FINISHED")
            db.execute("UPDATE trials SET status='FINISHED',cleanup=?,receipt=?,stop_reason=? WHERE idx=?",
                       (cleanup, name, stop, index))

    def halt(self, reason):
        """A guard/audit/config stop cannot silently become another allowed session."""
        if not isinstance(reason, str) or not reason:
            raise Hold("STOP_REASON_MISSING")
        with self.transaction() as db:
            db.execute("UPDATE cohort SET status=? WHERE status='SEALED'", ("HOLD:" + reason,))

    def end(self, receipt):
        raw = Path(receipt).read_bytes()
        proof = json.loads(raw)
        if proof.get("session_id") != self.session_id or proof.get("cleanup") != "CLEAN":
            raise Hold("SESSION_CLEANUP_NOT_VERIFIED")
        target = self.directory / digest(raw)
        if not target.exists():
            write_once(target, raw)
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM trials WHERE status!='FINISHED' OR cleanup!='CLEAN'").fetchone():
                raise Hold("TRIAL_CLEANUP_UNRESOLVED")
            changed = db.execute("UPDATE sessions SET status='CLEAN',receipt=? WHERE id=? AND status='OPEN'",
                                 (digest(raw), self.session_id)).rowcount
            if changed != 1:
                raise Hold("SESSION_NOT_OPEN")

    def close_cohort(self, *, early=False):
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM sessions WHERE status!='CLEAN'").fetchone():
                raise Hold("SESSION_UNRESOLVED")
            count = db.execute("SELECT count(*) FROM trials WHERE status='FINISHED'").fetchone()[0]
            if count != 40 and not early:
                raise Hold("COHORT_INCOMPLETE")
            db.execute("UPDATE cohort SET status='CLOSED'")
        # Caller may now export H/S. Unstarted trials are permanently NOT_RUN.
        return {"attempted": count, "not_run": 40 - count, "status": "CLOSED"}
