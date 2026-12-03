"""Field Visit Planner: core logic.

Everything here is pure functions (no printing, no file writes) so it is
easy to test. The command-line interface lives in cli.py.
"""
import json
from collections import defaultdict
from datetime import datetime

DATE_FORMAT = "%Y-%m-%d %H:%M"
MIN_TRAVEL_MINUTES = 60
REQUIRED_TEXT_FIELDS = ("staff", "client", "city")
VALID_STATUSES = ("Pending", "Done", "Late")


def load_visits(path):
    """Read the visit list from a JSON file."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Visit file must contain a JSON list of visits")
    return data


def parse_time(value):
    """Turn 'YYYY-MM-DD HH:MM' into a datetime, or return None if it is not valid."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), DATE_FORMAT)
    except ValueError:
        return None


def validate_visit(visit, seen_ids):
    """Return a list of problems with one record (an empty list means it is valid)."""
    if not isinstance(visit, dict):
        return ["Record is not an object"]

    problems = []
    vid = visit.get("id")
    # bool is a subclass of int in Python, so exclude it explicitly.
    if not isinstance(vid, int) or isinstance(vid, bool):
        problems.append("Missing or non-numeric id")
    elif vid in seen_ids:
        problems.append(f"Duplicate id {vid}")

    for field in REQUIRED_TEXT_FIELDS:
        value = visit.get(field)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"Missing or empty '{field}'")

    start = parse_time(visit.get("start"))
    end = parse_time(visit.get("end"))
    if start is None:
        problems.append(f"Invalid start time {visit.get('start')!r} (expected YYYY-MM-DD HH:MM)")
    if end is None:
        problems.append(f"Invalid end time {visit.get('end')!r} (expected YYYY-MM-DD HH:MM)")
    if start and end and end <= start:
        problems.append(f"End time ({visit['end']}) is not after start time ({visit['start']})")

    return problems


def analyse(visits):
    """Check every visit and return {visit_id_or_index: [flag messages]}.

    Invalid records are flagged but left out of the overlap and travel
    checks, because their times cannot be trusted.
    """
    flags = defaultdict(list)
    seen_ids = set()
    valid_by_staff = defaultdict(list)

    for index, visit in enumerate(visits):
        key = visit_key(visit, index)
        problems = validate_visit(visit, seen_ids)
        if isinstance(visit, dict) and isinstance(visit.get("id"), int):
            seen_ids.add(visit["id"])
        if problems:
            flags[key].extend(f"INVALID: {p}" for p in problems)
        else:
            valid_by_staff[visit["staff"].strip()].append(visit)

    for staff, items in valid_by_staff.items():
        items.sort(key=lambda v: parse_time(v["start"]))

        # Overlaps: compare every pair, because a long visit can overlap
        # more than just the next one. The list is small, so O(n^2) is fine.
        for i, a in enumerate(items):
            a_end = parse_time(a["end"])
            for b in items[i + 1:]:
                b_start = parse_time(b["start"])
                if b_start >= a_end:
                    break  # sorted by start, so no later visit can overlap a
                flags[a["id"]].append(f"OVERLAP with visit {b['id']} ({b['client']})")
                flags[b["id"]].append(f"OVERLAP with visit {a['id']} ({a['client']})")

        # Travel: look at each visit and the one straight after it.
        for a, b in zip(items, items[1:]):
            if a["city"].strip().lower() == b["city"].strip().lower():
                continue
            gap = (parse_time(b["start"]) - parse_time(a["end"])).total_seconds() / 60
            # A negative gap means the visits overlap, which is already
            # flagged as OVERLAP, so don't also report "-30 min" of travel.
            if 0 <= gap < MIN_TRAVEL_MINUTES:
                flags[b["id"]].append(
                    f"TRAVEL: only {int(gap)} min to get from {a['city']} "
                    f"(visit {a['id']}) to {b['city']} (needs {MIN_TRAVEL_MINUTES})"
                )

    return dict(flags)


def visit_key(visit, index):
    """Use the visit id where possible, otherwise its position in the file."""
    if isinstance(visit, dict) and isinstance(visit.get("id"), int):
        return visit["id"]
    return f"row{index + 1}"


def schedules_by_staff(visits):
    """Group visits by staff, each list sorted by start time.

    Records with an unreadable start time go to the end of the list.
    """
    groups = defaultdict(list)
    for visit in visits:
        if not isinstance(visit, dict):
            continue
        staff = visit.get("staff")
        name = staff.strip() if isinstance(staff, str) and staff.strip() else "(no staff)"
        groups[name].append(visit)
    for items in groups.values():
        items.sort(key=lambda v: (parse_time(v.get("start")) is None,
                                  parse_time(v.get("start")) or datetime.min))
    return dict(sorted(groups.items()))


def day_of(visit):
    start = parse_time(visit.get("start")) if isinstance(visit, dict) else None
    return start.strftime("%Y-%m-%d") if start else "Unknown date"


def daily_summary(visits, statuses, flags):
    """Return {day: {total, done, late, flagged}}, grouped by the start date."""
    summary = defaultdict(lambda: {"total": 0, "done": 0, "late": 0, "flagged": 0})
    for index, visit in enumerate(visits):
        key = visit_key(visit, index)
        row = summary[day_of(visit)]
        row["total"] += 1
        status = statuses.get(str(key), "Pending")
        if status == "Done":
            row["done"] += 1
        elif status == "Late":
            row["late"] += 1
        if flags.get(key):
            row["flagged"] += 1
    return dict(sorted(summary.items()))


def set_status(statuses, visits, visit_id, status):
    """Return a new statuses dict with visit_id set to status. Raises ValueError on bad input."""
    status = status.strip().capitalize()
    if status not in VALID_STATUSES:
        raise ValueError(f"Status must be one of {', '.join(VALID_STATUSES)}")
    ids = {v.get("id") for v in visits if isinstance(v, dict)}
    if visit_id not in ids:
        raise ValueError(f"No visit with id {visit_id}")
    updated = dict(statuses)
    updated[str(visit_id)] = status
    return updated


# ---------------------------------------------------------------------------
# Helpers for the interactive web page. They live here, next to the rules,
# so the web page never has its own copy of a rule.
# ---------------------------------------------------------------------------

# Plain-English help for each kind of flag. The web page shows this when a
# flag is clicked.
FLAG_HELP = {
    "OVERLAP": {
        "title": "Double-booked",
        "explain": "The same person has two visits at the same time, "
                   "so they cannot attend both.",
        "fix": "Move one of the visits, or give it to someone else.",
    },
    "TRAVEL": {
        "title": "Not enough travel time",
        "explain": f"The visit before this one is in a different city, and "
                   f"there are less than {MIN_TRAVEL_MINUTES} minutes to get here.",
        "fix": f"Start this visit later, so there are at least "
               f"{MIN_TRAVEL_MINUTES} minutes between the two.",
    },
    "INVALID": {
        "title": "Bad record",
        "explain": "Something in this record is missing or impossible, so it "
                   "is left out of the overlap and travel checks.",
        "fix": "Correct the record (the message says which field is wrong).",
    },
}


def flag_kind(message):
    """Return OVERLAP, TRAVEL or INVALID for a flag message from analyse()."""
    return message.split(":")[0].split(" ")[0]


def next_id(visits):
    """The id a new visit should get: one more than the biggest id so far."""
    ids = [v["id"] for v in visits
           if isinstance(v, dict) and isinstance(v.get("id"), int)
           and not isinstance(v.get("id"), bool)]
    return max(ids, default=0) + 1


def make_visit(fields, visits):
    """Build a new visit from form fields and check it with validate_visit.

    Returns (visit, problems). The visit should only be saved when the
    problems list is empty.
    """
    visit = {"id": next_id(visits)}
    for name in ("staff", "client", "city", "start", "end"):
        value = fields.get(name, "")
        visit[name] = value.strip() if isinstance(value, str) else ""
    seen_ids = {v.get("id") for v in visits if isinstance(v, dict)}
    return visit, validate_visit(visit, seen_ids)
