"""Compare Blekinge schedule snapshots on identical local GTFS service dates.

Inspection is strict before accepting a new baseline. A comparison may still
describe a missing line on either side as a coverage issue for human review.
"""

from collections import Counter
from datetime import date, timedelta
from hashlib import file_digest
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from engine.gtfs import FeedInfo, _rows, read_feed
from engine.report import compare_feeds


AGENCY = "Blekingetrafiken"


class IncompleteWindow(ValueError):
    """A verified snapshot has no active service on a required line in this window."""


def _window(start: date, days: int, routes: set[str]) -> list[date]:
    if type(start) is not date or type(days) is not int or not 1 <= days <= 20_000:
        raise ValueError("Use a service date and a positive day count within the report's 20,000-pair limit")
    if days > (date.max - start).days + 1:
        raise ValueError("Service window extends beyond the calendar")
    if not isinstance(routes, (set, frozenset)) or not routes or any(
        not isinstance(label, str) or not label or label != label.strip() or not label.isprintable()
        for label in routes
    ):
        raise ValueError("Provide a nonempty set of public route labels")
    return [start + timedelta(days=i) for i in range(days)]


def _digest(path: Path) -> str:
    try:
        with path.open("rb") as stream:
            return file_digest(stream, "sha256").hexdigest()
    except OSError as exc:
        raise ValueError(f"Cannot read snapshot {path.name}: {exc}") from exc


def _inspect(path: Path, dates: list[date], routes: set[str]) -> tuple[dict, str]:
    digest = _digest(path)
    metadata = FeedInfo()
    trips = read_feed(path, set(dates), routes, agency=AGENCY, metadata=metadata)

    # An empty selection from an unrelated feed must never look like a lost
    # line. Require the named operator even when there are no selected trips.
    try:
        with ZipFile(path) as archive:
            agencies = [a for a in _rows(archive, "agency", "agency_name") if a["agency_name"] == AGENCY]
    except (OSError, EOFError, BadZipFile) as exc:
        raise ValueError(f"Cannot verify the agency in {path.name}") from exc
    if len(agencies) != 1 or agencies[0].get("agency_timezone", "Europe/Stockholm") != "Europe/Stockholm":
        raise ValueError(f"Expected one {AGENCY} agency in Europe/Stockholm")
    if digest != _digest(path):
        raise ValueError("Snapshot changed during inspection")

    version = metadata.version
    try:
        if not version or date.fromisoformat(version).isoformat() != version:
            raise ValueError
    except ValueError as exc:
        raise ValueError(f"{path.name} requires feed_info.txt feed_version as YYYY-MM-DD") from exc

    labels = sorted(routes)
    daily = {}
    for day in dates:
        if any(j.agency != AGENCY for j in trips[day]):
            raise ValueError(f"Unexpected agency on {day}")
        counts = Counter(j.route for j in trips[day])
        daily[day.isoformat()] = {label: counts[label] for label in labels}
    return {"version": version, "daily": daily}, digest


def _require_service(routes: set[str], *snapshots: dict) -> None:
    active = {route for snapshot in snapshots for counts in snapshot["daily"].values()
              for route, total in counts.items() if total}
    if missing := routes - active:
        raise IncompleteWindow(f"No active {AGENCY} service in this window for routes {', '.join(sorted(missing))}")


def inspect_snapshot(path: Path, start: date, days: int, routes: set[str], *,
                     expected_version: str | None = None) -> dict:
    """Return version and complete date/route counts, including zero days."""
    snapshot, _ = _inspect(path, _window(start, days, routes), routes)
    if expected_version is not None and snapshot["version"] != expected_version:
        raise ValueError("Snapshot version does not match the archive date")
    _require_service(routes, snapshot)
    return snapshot


def compare(old_path: Path, new_path: Path, start: date, days: int, routes: set[str]) -> dict:
    """Compare revisions, preserving all evidence and flagging large count changes.

    A missing side, halving or doubling of daily records is a review signal.
    The report retains the original engine decisions, including coverage cases.
    """
    dates = _window(start, days, routes)
    old, old_hash = _inspect(old_path, dates, routes)
    new, new_hash = _inspect(new_path, dates, routes)
    if old["version"] > new["version"]:
        raise ValueError("The new snapshot has an older feed_version")
    _require_service(routes, old, new)

    pairs, skipped, diagnostics = [], [], []
    for day in dates:
        stamp = day.isoformat()
        left, right = old["daily"][stamp], new["daily"][stamp]
        if not any(left.values()) and not any(right.values()):
            skipped.append(stamp)
            continue
        pairs.append((day, day))
        for route, before in left.items():
            after = right[route]
            if before == after:
                continue
            if not before or not after:
                kind = "missing"
            elif after * 2 <= before:
                kind = "drop"
            elif after >= before * 2:
                kind = "surge"
            else:
                continue
            diagnostics.append({"kind": kind, "date": stamp, "route": route, "old": before, "new": after})

    try:
        report = compare_feeds(old_path, new_path, pairs, routes=routes, agency=AGENCY)
    except OSError as exc:
        raise ValueError("Unable to read snapshots during comparison") from exc
    if report["hashes"] != [old_hash, new_hash]:
        raise ValueError("Snapshot changed between inspection and comparison")
    return {"report": report, "skipped": skipped, "diagnostics": diagnostics}
