"""Cross-check the nine December journeys in the local, retained timetable.

Read-only. This report never authorizes a warning or asserts that a vehicle ran.
"""
import argparse
from contextlib import closing
import csv
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re
import sqlite3
import sys
from zipfile import BadZipFile
import zlib

from .review import review
from .run import MAX_AGE, utcnow
from .server import ROOT
from .store import Store, digest, encode
from .transition import PILOT, seconds, snapshot
from .verification_gtfs import inspect

CROSS_CHECK = "pilot-cross-check/1"
STATES = {"verified", "disagrees", "uncertain", "outside", "unconfirmed"}


@lru_cache(maxsize=1)
def _extract(payload, version):
    # The dashboard can be read repeatedly, including during acquisition of
    # the next edition. No mutable object escapes the cache.
    try:
        return inspect(payload, version, PILOT)
    except (ValueError, KeyError, TypeError, csv.Error, OSError, BadZipFile,
            EOFError, zlib.error, NotImplementedError, RuntimeError):
        return None


def _matches(result, row):
    records = result["records"]
    expected = seconds(row["arrival"])
    return (result["outcome"] == "match" and isinstance(records, list) and 0 < len(records) <= 32 and
            len({r["trip"] for r in records}) == len(records) and
            all(isinstance(r["trip"], str) and 0 < len(r["trip"]) <= 128 and
                r["reason"] == "match" and r["arrival"] == expected for r in records))


def cross_check(payload, version, evidence):
    """Compare two independent code paths over the same filtered bytes.

    Multiple records can agree on the same pair of scheduled times. Require
    every matching trip ID on both sides. Do not select one as a replacement.
    An unsupported feed disables this optional check only.
    """
    try:
        if not isinstance(payload, bytes) or len(payload) > 16 * 1024**2:
            return None
        if evidence["sha256"] != digest(payload):
            return None
        raw = _extract(payload, version)
        if raw is None:
            return None
        rows = []
        for observed, recorded, target in zip(raw, evidence["results"], PILOT, strict=True):
            ids = observed["trips"]
            if observed["outside"] and recorded == {"outcome": "outside", "records": []}:
                state = "outside"
            elif observed["nearby"] or observed["uncertain"]:
                state = "uncertain"
            elif observed["outside"] or recorded["outcome"] == "outside":
                state = "disagrees"
            elif not ids and recorded["outcome"] != "match":
                state = "unconfirmed"
            elif (_matches(recorded, target) and
                  sorted(ids) == [r["trip"] for r in recorded["records"]]):
                state = "verified"
            else:
                state = "disagrees"
            rows.append({"state": state, "trips": len(ids), "nearby": observed["nearby"]})
        return {"format": CROSS_CHECK, "sha256": evidence["sha256"], "version": version,
                "captureSha256": digest(encode(evidence)), "rows": rows}
    except (TypeError, KeyError, ValueError, RecursionError):
        return None


def _valid(proof, event, evidence):
    """Validate the event-bound copy without reconstructing a missing check."""
    try:
        if (set(proof) != {"format", "sha256", "version", "captureSha256", "rows"} or
                not re.fullmatch(r"[a-f0-9]{64}", proof["sha256"]) or
                not isinstance(proof["rows"], list) or not isinstance(evidence["results"], list) or
                proof["format"] != CROSS_CHECK or proof["sha256"] != evidence["sha256"] or
                proof["version"] != event["version"] or proof["captureSha256"] != digest(encode(evidence))):
            return False
        for row, item, target in zip(proof["rows"], evidence["results"], PILOT, strict=True):
            if (set(row) != {"state", "trips", "nearby"} or row["state"] not in STATES or
                    any(type(row[k]) is not int or row[k] < 0 for k in ("trips", "nearby")) or
                    row["nearby"] and row["state"] != "uncertain"):
                return False
            if row["state"] == "verified" and (not _matches(item, target) or
                                               row["trips"] != len(item["records"])):
                return False
            if row["state"] == "outside" and (row["trips"] or item != {"outcome": "outside", "records": []}):
                return False
            if row["state"] == "unconfirmed" and (row["trips"] or item["outcome"] in {"match", "outside"}):
                return False
        return True
    except (TypeError, KeyError, ValueError, RecursionError):
        return False


def _attempt(event, proof, i, latest, baseline):
    day = PILOT[i]["date"]
    if not event["version"] or event["start"] != day or event["end"] < day or day in event["skipped"]:
        return "unavailable"
    if (event["published"] != event["version"] or
            not 0 <= (datetime.fromisoformat(day) - datetime.fromisoformat(event["version"])).days <= MAX_AGE):
        return "unverifiedSource"
    if proof is None or event["evidence"] is None:
        return "unmeasured"
    if (not _valid(proof, event, event["evidence"]) or
            latest and (not baseline or baseline != proof)):
        return "invalid"
    return proof["rows"][i]["state"]


def _classify(row, i, week, proofs, baseline):
    day = row["date"]
    cutoff = datetime.fromisoformat(day+"T"+row["departure"]+":00+01:00")
    events = week["observations"]
    before, later = [], []
    for event in events:
        if event["localDate"] != day:
            continue
        key = event["id"]
        result = _attempt(event, proofs[key], i, bool(week["baseline"] and key == week["baseline"]["id"]),
                          baseline)
        checks = before if datetime.fromisoformat(event["checked"]) < cutoff else later
        checks.append({"id": key, "state": result})
    early = sum(c["state"] == "verified" for c in before)
    late = sum(c["state"] == "verified" for c in later)
    conflict = any(c["state"] in {"disagrees", "uncertain", "unconfirmed", "outside", "invalid"}
                   for c in before+later)
    if week["historyPruned"] and (not events or events[0]["localDate"] >= day):
        state = "partialHistory"
    elif (early or late) and conflict:
        state = "mixed"
    elif before:
        state = before[-1]["state"]
    elif late:
        state = "late"
    elif later or (events and events[-1]["localDate"] > day):
        # Even a failed check has a completion time. With no earlier attempt,
        # it proves that the window closed, never that a journey matched.
        state = "missed"
    else:
        state = "pending"
    return {**{k: row[k] for k in ("date", "route", "departure", "arrival")}, "state": state,
            "lastBefore": before[-1] if before else None, "lastLater": later[-1] if later else None,
            "beforeCount": early, "laterCount": late}


def verify_snapshot(data, week, db):
    """Compare a retained baseline and dated observations in one read transaction."""
    if data["mode"] != "local" or data.get("simulation") or week["format"] != "pilot-week/1":
        raise ValueError("Only a local pilot week is eligible")
    proofs = {e["id"]: e.get("pilotVerification") for e in data["events"]}
    if list(reversed(proofs)) != [e["id"] for e in week["observations"]]:
        raise ValueError("History does not match the pilot week")
    base = week["baseline"]
    baseline = None
    if base:
        meta, payload = Store.baseline(db)
        if not meta or meta["date"] != base["version"] or meta["sha256"] != base["digest"]:
            raise ValueError("The baseline changed during verification")
        baseline = cross_check(payload, base["version"], base["evidence"])
    rows = [_classify(row, i, week, proofs, baseline) for i, row in enumerate(PILOT)]
    return {"format": "pilot-verification/1", "baseline": baseline, "rows": rows}


def _references(data, rows):
    """Keep the original completion times and file identities beside the last
    before/after observations. A later baseline cannot supply missing records.
    """
    events = {e["id"]: e for e in data["events"]}
    refs = {}
    for i, row in enumerate(rows):
        for side in ("lastBefore", "lastLater"):
            attempt = row[side]
            if not attempt:
                continue
            key = attempt["id"]
            event = events[key]
            evidence = event.get("pilotEvidence")
            ref = refs.setdefault(key, {
                "checked": event["checked"], "status": event["status"], "issue": event["issue"],
                "published": event["published"], "version": event["version"],
                "sourceSha256": event["digest"], "filteredSha256": None, "matches": [],
            })
            if attempt["state"] == "verified":
                ref["filteredSha256"] = evidence["sha256"]
                ref["matches"].append({"route": row["route"], "departure": row["departure"],
                                       "tripIds": [r["trip"] for r in evidence["results"][i]["records"]]})
    return refs


def verified_week(folder, now=None, interval_minutes=360, *, pilot_windows=False):
    """Keep the original observations beside their review for private analysis."""
    if type(interval_minutes) is not int or not 60 <= interval_minutes <= 1440:
        raise ValueError("Use a check interval of 60 to 1440 minutes")
    path = (Path(folder) / "monitor.sqlite3").resolve()
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=1.5)) as db:
        db.execute("BEGIN")
        data = Store.snapshot(db)
        week = snapshot(data, db)
        audited = verify_snapshot(data, week, db)
    clock = review(week, now or utcnow(), interval_minutes, pilot_windows=pilot_windows)
    indexed = {(r["date"], r["route"]): r for r in clock["rows"]}
    output = []
    baseline = audited["baseline"]
    for i, row in enumerate(audited["rows"]):
        current = indexed[row["date"], row["route"]]
        state = row["state"]
        # The retained-history state cannot infer that time has passed without
        # a later check. Only this read, using an explicit clock, can do so.
        if current["window"] == "closed" and state == "pending":
            state = "missed"
        if current["window"] == "open" and state == "verified":
            state = "provisional"
        output.append({**row, "state": state, "window": current["window"], "nextSlot": current["nextSlot"],
                       "archive": baseline["rows"][i] if baseline else None})
    report = {"format": "pilot-verification-review/1", "asOf": clock["asOf"],
              "lastCheck": clock["lastCheck"], "latestSource": clock["latestSource"],
              "historyPruned": week["historyPruned"], "estimatedNext": clock["estimatedNext"],
              "baseline": {k: v for k, v in baseline.items() if k != "rows"} if baseline else None,
              "references": _references(data, output), "rows": output}
    return data, week, report


def verified_snapshot(folder, now=None, interval_minutes=360, *, pilot_windows=False):
    data, _, report = verified_week(folder, now, interval_minutes, pilot_windows=pilot_windows)
    return data, report


def read_verification(folder, now=None, interval_minutes=360, *, pilot_windows=False):
    """Independent archive check, retained proof and actual Stockholm cutoff."""
    return verified_snapshot(folder, now, interval_minutes, pilot_windows=pilot_windows)[1]


def readable(result):
    base = result["baseline"]
    signal = result["latestSource"]
    source = (f'{signal["state"]} (edition {signal["version"] or "unknown"}, '
              f'advertised {signal["published"] or "unknown"})') if signal else "unknown"
    lines = ["Stockholm " + result["asOf"], "Last check " + str(result["lastCheck"] or "none"),
             "Latest source " + source,
             "Estimated next check " + str(result["estimatedNext"] or "unknown"),
             "Filtered ZIP " + (base["sha256"] if base else "unverified"),
             "Travel date  Line   Times        ZIP         Service-day proof   Before/Later   Next slot"]
    for row in sorted(result["rows"], key=lambda r: (r["date"], r["departure"])):
        archive = row["archive"]
        reading = archive["state"] if archive else "unavailable"
        lines.append(f'{row["date"]}   {row["route"]:<6} {row["departure"]}-{row["arrival"]}  '
                     f'{reading:<11} {row["state"]:<19} {row["beforeCount"]:>2} / {row["laterCount"]:<2}         '
                     f'{row["nextSlot"]}')
    lines.append("Archive agreement cannot establish a timely check or actual operation. No rider alerts.")
    return "\n".join(lines)


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--directory", type=Path, default=ROOT / "reports" / "monitor")
    cli.add_argument("--interval-minutes", type=int, default=360)
    cli.add_argument("--pilot-windows", action="store_true", help="Match a watcher using the temporary pilot interval")
    cli.add_argument("--text", action="store_true")
    opts = cli.parse_args(args)
    folder = opts.directory.resolve()
    if any(folder.is_relative_to(ROOT / reserved) for reserved in ("dist", "public")):
        cli.error("Keep the monitor database outside public and dist.")
    result = read_verification(folder, interval_minutes=opts.interval_minutes, pilot_windows=opts.pilot_windows)
    print(readable(result) if opts.text else json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, sqlite3.Error, ValueError) as error:
        print("Verification unavailable.", error, file=sys.stderr)
        sys.exit(1)
