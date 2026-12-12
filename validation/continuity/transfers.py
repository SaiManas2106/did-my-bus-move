"""Audit the national transfer rules before filtering by agency or line.

A generic minimum is a connection time in seconds. Zero does not establish
permission to stay aboard. Preserve every same-stop rule and its trip scope.
"""
import argparse
from collections import Counter
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile


STAMPS = ("20260715", "20260716", "20261209", "20261210")
STOPS = ("740032468", "740017979", "740011106")
FIELDS = ("from_stop_id", "to_stop_id", "transfer_type", "min_transfer_time",
          "from_trip_id", "to_trip_id")
REFERENCE = Path(__file__).with_name("transfers.json")
FROZEN = "941e4f2bbe6ca56a42e66c0eef57f0ebe9e3c1d7c11d927ef5903c2da4b2ac36"


def records(source, name, fields, *, exact=False):
    if source.namelist().count(name) != 1:
        raise ValueError(f"Expected one {name}")
    with io.TextIOWrapper(source.open(name), encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        # An unknown transfer column could narrow a rule to a route or service.
        if (len(set(header)) != len(header) or not all(header)
                or not set(fields).issubset(header) or (exact and len(header) != len(fields))):
            raise ValueError(f"Unexpected {name} columns")
        for row in reader:
            if not row:
                continue
            if len(row) != len(header) or any(v != v.strip() or not v.isprintable() for v in row):
                raise ValueError(f"Malformed {name} row {reader.line_num}")
            yield dict(zip(header, row))


def validate_rule(row):
    start, end = row["from_stop_id"], row["to_stop_id"]
    a, b = row["from_trip_id"], row["to_trip_id"]
    kind, seconds = row["transfer_type"], row["min_transfer_time"]
    if kind not in ("", "0", "1", "2", "3", "4", "5"):
        raise ValueError(f"Unknown transfer type {kind!r}")
    if kind in ("4", "5"):
        if not a or not b or a == b:
            raise ValueError("Invalid linked trips")
    elif not start or not end:
        raise ValueError("Missing transfer stop")
    if kind == "2" or seconds:
        if not seconds.isascii() or not seconds.isdecimal() or len(seconds) > 10:
            raise ValueError(f"Invalid minimum transfer time {seconds!r}")


def minima(rows):
    """Report a minimum only when no other same-stop rule competes."""
    result = dict.fromkeys(STOPS)
    for stop in STOPS:
        matches = [r for r in rows if r["from_stop_id"] == r["to_stop_id"] == stop]
        if len(matches) == 1:
            rule = matches[0]
            if rule["transfer_type"] == "2" and not rule["from_trip_id"] and not rule["to_trip_id"]:
                result[stop] = int(rule["min_transfer_time"])
    return result


def inspect(path, stamp):
    version = date.fromisoformat(stamp).isoformat()
    counts = Counter()
    rows = []
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        with ZipFile(stream) as source:
            feed = list(records(source, "feed_info.txt", ("feed_version",)))
            if len(feed) != 1 or feed[0]["feed_version"] != version:
                raise ValueError(f"Expected one feed version matching {stamp}")
            for row in records(source, "transfers.txt", FIELDS, exact=True):
                validate_rule(row)
                counts[row["transfer_type"] or "0"] += 1
                if row["from_stop_id"] in STOPS and row["from_stop_id"] == row["to_stop_id"]:
                    rows.append(row)
    if not counts:
        raise ValueError("Empty transfers.txt")
    return {"sha256": digest, "feedVersion": version, "counts": dict(counts),
            "rows": rows, "minima": minima(rows)}


def frozen(path=REFERENCE):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FROZEN:
        raise ValueError("Changed national transfer evidence")
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="compare all editions with the frozen evidence")
    parser.add_argument("--output", type=Path, help="write a separate audit file")
    args = parser.parse_args()
    if args.output and args.output.resolve() == REFERENCE.resolve():
        parser.error("Use a separate output path to preserve the frozen evidence.")
    try:
        results = {stamp: inspect(args.directory / f"sweden-{stamp}.zip", stamp) for stamp in STAMPS}
        if args.check:
            expected = frozen()
            for stamp in STAMPS:
                if results[stamp] != expected[stamp]:
                    raise ValueError(f"Archive or transfer evidence changed for {stamp}")
            print(f"Verified the {len(STAMPS)} original national archives and same-stop transfer rules.")
        if args.output:
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8", newline="\n")
        elif not args.check:
            print(json.dumps(results, ensure_ascii=False, indent=2))
    except (OSError, ValueError, BadZipFile, csv.Error) as error:
        parser.exit(1, f"Transfer audit failed: {error}\n")


if __name__ == "__main__":
    main()
