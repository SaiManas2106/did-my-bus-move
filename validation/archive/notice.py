"""Link unconfirmed announcements to strictly scoped evidence for human review."""

AGENCY = "Blekingetrafiken"


def _retained(rows, case, at):
    """Only point to a unique, unchanged record at the published old time.

    Use the same boarding, direction and explicit label rules as the scorer.
    Both dates must identify the same row. Similar times and nearby stops do
    not establish identity, and a new service has no predecessor to link.
    """
    route, stop, start, end, previous, _ = case
    if previous is None:
        return []
    before, after = [], []
    for index, row in enumerate(rows):
        if (row["route"], row["oldDate"], row["newDate"]) != (route, start, end):
            continue
        for key, matches in (("before", before), ("after", after)):
            side = row[key]
            if side and side["agency"] == AGENCY and at(side, stop, previous, route):
                matches.append(index)
    if len(before) == 1 and before == after and rows[before[0]]["kind"] == "unchanged":
        return before
    return []


def notice_cases(results, rows, url, at):
    """Generate separate review entries without modifying matches or scores."""
    cases = []
    for case, finding, _ in results:
        if finding != "unconfirmed":
            continue
        route, stop, start, end, previous, expected = case
        cases.append({
            "id": f"n{len(cases) + 1}", "kind": "notice",
            "agency": AGENCY, "route": route, "oldDate": start, "newDate": end,
            "rows": _retained(rows, case, at), "conflict": None, "counts": None,
            "notice": {"stop": stop, "previous": previous, "time": expected, "url": url},
        })
    return cases
