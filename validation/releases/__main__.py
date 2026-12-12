"""Replay December national file revisions and the original metadata conflicts."""
import argparse
from datetime import date, datetime, time, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine.gtfs import read_feed
from monitor.run import check
from monitor.source import _validate, _version, InvalidSource
from monitor.store import ROUTES, Store
from validation.accuracy.scoring import clock
from validation.archive.extract import digest, extract
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

HERE = Path(__file__).parent
FILES = HERE / "fixtures"
INPUTS = SNAPSHOTS["releases"]
HASH = "c4dedb3417567bcf330ff38bece1aa7b5828809439b497c42aae05fae03f1e4f"
SERVICE = date(2026, 12, 14)
REFERENCE = HERE / "result.json"


def sources():
    data = (HERE / "sources.json").read_bytes().replace(b"\r\n", b"\n")
    items = json.loads(data)
    if sha256(data).hexdigest() != HASH or list(items) != list(INPUTS):
        raise ValueError("Check original December archive identities and order")
    verify(FILES, INPUTS)
    return items


def verify_originals(root):
    """Check all national bytes. Do not repair or rename a conflicting edition."""
    with TemporaryDirectory() as work:
        temp = Path(work)
        for stamp, item in sources().items():
            path = root / f"sweden-{stamp}.zip"
            if digest(path) != item["sha256"]:
                raise ValueError(f"{stamp} national digest changed")
            name = f"blekinge-{stamp}.zip"
            try:
                _validate(path, date.fromisoformat(stamp))
            except InvalidSource as error:
                if not item["metadataOnly"] or "version does not match" not in str(error):
                    raise
                with ZipFile(path) as raw, ZipFile(FILES / name) as fixture:
                    if (fixture.namelist() != ["feed_info.txt"] or
                            raw.read("feed_info.txt") != fixture.read("feed_info.txt")):
                        raise ValueError("Metadata source changed")
            else:
                if item["metadataOnly"]:
                    raise ValueError("Revisit the metadata hold")
                extract(path, temp)
                freeze(stamp, temp, temp / "filtered", labels=set(ROUTES))
                verify(temp / "filtered", {stamp: INPUTS[stamp]})


def observation(path):
    trips = read_feed(path, {SERVICE}, {"150"}, agency="Blekingetrafiken")[SERVICE]
    matches = [t for t in trips if t.stops[0].stop_id == "740000104" and
               t.stops[0].pickup and t.stops[0].departure == 20700 and t.stops[0].exact]
    if len(matches) != 1:
        raise ValueError("No unique 05:45 from Kallinge torg")
    t, = matches
    last = t.stops[-1]
    calls = [c for c in t.stops[1:-1] if c.stop_id == "740020510"]
    if (len(calls) != 1 or not calls[0].pickup or not calls[0].exact or calls[0].departure is None
            or last.stop_id != "740023372" or not last.dropoff or not last.exact or last.arrival is None):
        raise ValueError("The scheduled stop pair is no longer verifiable")
    return {"time": clock(calls[0].departure), "arrival": clock(last.arrival),
            "calls": len(t.stops), "trip": t.trip_id}


def process(directory, stamp, item, start):
    day = date.fromisoformat(stamp)
    path = FILES / f"blekinge-{stamp}.zip"
    with ZipFile(path) as z:
        version = _version(z.read("feed_info.txt"))

    def archive(scratch, today, *, previous, routes):
        _validate(path, day)
        if item["metadataOnly"]:
            raise ValueError("Do not use a metadata-only sample as a timetable")
        return {"path": path, "date": version, "sha256": item["sha256"]}

    # Reopen the private checkpoint on every observation to exercise restarts.
    store = Store(directory)
    with store.writer() as db:
        prior, _ = store.baseline(db)
    event = check(store, fetch=archive, advertised=lambda: None,
                  now=datetime.combine(day, time(9), timezone.utc), start=start)
    with store.writer() as db:
        accepted, _ = store.baseline(db)
    if event["status"] == "held":
        if accepted != prior or (item["metadataOnly"] and
                (event["issue"] != "invalid" or event["report"] or version == day.isoformat())):
            raise ValueError("A held edition must not advance the checkpoint")
        details = {"time": None}
    else:
        if not accepted or accepted["sha256"] != item["sha256"] or item["metadataOnly"]:
            raise ValueError("Expected the current accepted file")
        details = observation(path)
    if event["report"]:
        report = json.loads(store.report(event["id"]))
        if report["hashes"] != event["inputs"]:
            raise ValueError("Report input mismatch")
        if event["status"] == "updated":
            rows = [r for r in report["rows"] if r["newDate"] == SERVICE.isoformat()
                    and r["after"] and r["after"]["id"] == details["trip"]]
            if len(rows) != 1 or clock(rows[0]["after"]["calls"][
                    rows[0]["after"]["stopIds"].index("740020510")][2]) != details["time"]:
                raise ValueError("The monitor and raw trip disagree")
    return {"day": day.isoformat(), "version": version, "status": event["status"],
            "issue": event["issue"], "baseline": accepted["date"] if accepted else None,
            "diagnostics": event["diagnostics"], **details}


def evaluate():
    items = sources()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        events = [process(root / "main", stamp, item, SERVICE) for stamp, item in items.items()]
        # Change only the selected service window. The 3 December edition lacks
        # line 600 on Friday 11 December. Never treat its return as a new route.
        coverage = [process(root / "gap", s, items[s], date(2026, 12, 11))
                    for s in ("20261203", "20261204")][-1]
    return {"format": "archive-revisions/1", "service": SERVICE.isoformat(),
            "events": events, "earlierWindow": coverage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.originals:
        verify_originals(args.originals)
    result = evaluate()
    if args.check and json.dumps(result, sort_keys=True) != json.dumps(json.loads(REFERENCE.read_bytes()), sort_keys=True):
        raise ValueError("December release replay changed")
    if args.output:
        if args.output.resolve() in (REFERENCE.resolve(), (HERE / "sources.json").resolve()):
            parser.error("Use a separate output path")
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    for e in result["events"]:
        print(e["day"], e["version"], e["status"], e["baseline"], e["time"] or "withheld")
    print("Earlier window:", result["earlierWindow"]["issue"])


if __name__ == "__main__":
    main()
