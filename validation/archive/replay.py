"""Evaluate the fixed notice examples against GTFS output, without transmitting data."""
import argparse
from datetime import date
import json
from pathlib import Path

from engine.report import compare_feeds
from engine.match import normal
from validation.archive.notice import notice_cases

HERE = Path(__file__).parent
RELEASES = {
    "october": ("holdout.json", "20241009", "20241017"),
    "launch": ("holdout.json", "20241009", "20241021"),
    "december": ("expected.json", "20261203", "20261210"),
    "revision": ("expected.json", "20261210", "20261210"),
}

# Pin the observed outcomes, including the misses. A changed result prompts
# investigation, even if it increases the number of matches.
EXPECTED = {
    "october": ["unconfirmed"] * 6 + ["matched"] * 6,
    "launch": ["unconfirmed"] * 6 + ["matched"] * 6,
    "december": ["withheld", "withheld"] + ["matched"] * 4 + ["unconfirmed"],
    "revision": ["withheld"] + ["matched"] * 5 + ["unconfirmed"],
}

# Only the evidence scorer uses these display-name differences. The matcher
# sees the original, unaltered GTFS labels. Similar times do not imply identity.
ALIASES = {
    "Ryd bussterminal": "Ryd terminal", "Karlshamn": "Karlshamn Resecentrum",
    "Karlshamns resecentrum": "Karlshamn station",
    "Sölvesborgs resecentrum": "Sölvesborg station",
    "Verkö färjeterminal": "Verkö färjeterminalen",
    "Hasslö Horn": "Hasslö Horn kyrka", "Fur": "Fur sjukhus",
    "Ronneby resecentrum": "Ronneby station", "Bräkne-Hoby": "Bräkne-Hoby station",
    "Hörviks hamn": "Hörvik hamn",
}


DESTINATIONS = {
    "Lyckeby Slottsbacken": "Saltö", "Kallinge torg": "Bergåsa station",
    "Hasslö Horn": "Karlskrona centrum",
    "Ronneby resecentrum": "Sörbycenter", "Listerby E22": "Kuggeboda",
    "Karlshamns resecentrum": "Bräkne-Hoby station", "Bräkne-Hoby": "Karlshamn station",
}


def at(side, stop, clock, route):
    if side is None or clock is None:
        return False
    h, m = map(int, clock.split(":"))
    names = {normal(stop), normal(ALIASES.get(stop, stop))}
    expected = "Karlskrona Kungsplan" if route == "600" else DESTINATIONS.get(stop)
    calls = side["calls"]
    for i, (name, _, dep, pickup, _, exact) in enumerate(calls[:-1]):
        if normal(name) in names and dep == h * 3600 + m * 60 and pickup and exact:
            return not expected or any(n == expected and drop for n, _, _, _, drop, _ in calls[i+1:])
    return False


def outcome(case, rows):
    route, stop, start, end, old, new = case
    selected = [r for r in rows if r["route"] == route and r["oldDate"] == start and r["newDate"] == end]
    a = [r for r in selected if at(r["before"], stop, old, route)]
    b = [r for r in selected if at(r["after"], stop, new, route)]
    finding = "unconfirmed"
    if len(b) == 1 and not old and b[0]["kind"] == "added":
        if not any(at(r["before"], stop, new, route) for r in selected):
            finding = "matched"
    elif old and len(b) == len(a) == 1 and b[0] is a[0] and b[0]["kind"] in {
            "earlier", "later", "stop_pattern", "changed"}:
        finding = "matched"
    if finding != "matched" and any(r["kind"] == "review" for r in a + b):
        finding = "withheld"
    return finding, [r for r in selected if r in a or r in b]


def evaluate(root, release):
    filename, earlier, later = RELEASES[release]
    notice = json.loads((HERE / filename).read_text(encoding="utf-8"))
    cases = notice["cases"]
    pairs = sorted({(date.fromisoformat(c[2]), date.fromisoformat(c[3])) for c in cases})
    report = compare_feeds(root / f"blekinge-{earlier}.zip", root / f"blekinge-{later}.zip", pairs,
                           routes={c[0] for c in cases}, agency="Blekingetrafiken")
    results = [(c, *outcome(c, report["rows"])) for c in cases]
    if report.get("quality") is not None:
        report["quality"]["cases"].extend(notice_cases(results, report["rows"], notice["source"], at))
    return report, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE / "fixtures")
    parser.add_argument("--output", type=Path, help="Local directory for full reports")
    parser.add_argument("--check", action="store_true", help="Fail if any recorded outcome changed")
    args = parser.parse_args()
    for release in RELEASES:
        report, results = evaluate(args.root, release)
        if args.check and [s for _, s, _ in results] != EXPECTED[release]:
            raise SystemExit(f"Review changes to the {release} evidence before updating the baseline")
        print(release, "  ", report["counts"])
        for case, finding, _ in results:
            route, origin, _, _, a, b = case
            print(f"  {route:>3}  {origin:26} {a or 'new':>5} -> {b}  {finding}")
        print(f"Matched {sum(s == 'matched' for _, s, _ in results)} of {len(results)} notice examples")
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            target = args.output / f"{release}.json"
            report["source"] = "archive"
            target.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
