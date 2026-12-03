"""Field Visit Planner: command-line interface.

Usage:
    python cli.py                      # interactive menu
    python cli.py schedule             # each staff member's schedule
    python cli.py flags                # only the visits with problems
    python cli.py mark 3 done          # mark visit 3 as Done (or Late / Pending)
    python cli.py summary              # per-day totals
    python cli.py reset                # clear all Done/Late marks
Options:
    --file PATH      visit list to read (default: visits.json)
    --status PATH    where Done/Late marks are saved (default: status.json)
    --added PATH     visits added from the web page (default: added_visits.json)
"""
import argparse
import json
import os
import sys

import planner

HERE = os.path.dirname(os.path.abspath(__file__))


def load_statuses(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_added(path):
    """Visits added from the web page. They are kept in their own file so
    visits.json is never changed. No file yet means no added visits."""
    if not os.path.exists(path):
        return []
    return planner.load_visits(path)


def save_statuses(path, statuses):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(statuses, f, indent=2)


def print_schedule(visits, statuses, flags):
    # Look up each record's original position by identity, so two identical
    # records still get their own key.
    position = {id(v): i for i, v in enumerate(visits)}
    for staff, items in planner.schedules_by_staff(visits).items():
        print(f"\n=== {staff} ===")
        for visit in items:
            key = planner.visit_key(visit, position[id(visit)])
            status = statuses.get(str(key), "Pending")
            marker = "  !!" if flags.get(key) else ""
            print(f"  [{visit.get('id')}] {visit.get('start')} -> {visit.get('end')}  "
                  f"{visit.get('client')} ({visit.get('city')})  [{status}]{marker}")
            for message in flags.get(key, []):
                print(f"        - {message}")


def print_flags(visits, flags):
    if not flags:
        print("No problems found.")
        return
    print(f"\n{len(flags)} visit(s) need attention:")
    for index, visit in enumerate(visits):
        key = planner.visit_key(visit, index)
        if key in flags:
            name = visit.get("client") if isinstance(visit, dict) else "?"
            print(f"\n  Visit {key} ({name}):")
            for message in flags[key]:
                print(f"    - {message}")


def print_summary(visits, statuses, flags):
    rows = planner.daily_summary(visits, statuses, flags)
    print(f"\n{'Day':<14}{'Total':>7}{'Done':>7}{'Late':>7}{'Flagged':>9}")
    for day, r in rows.items():
        print(f"{day:<14}{r['total']:>7}{r['done']:>7}{r['late']:>7}{r['flagged']:>9}")


def mark(visits, statuses, status_path, visit_id, status):
    try:
        updated = planner.set_status(statuses, visits, int(visit_id), status)
    except ValueError as e:
        print(f"Error: {e}")
        return statuses
    save_statuses(status_path, updated)
    print(f"Visit {visit_id} marked as {updated[str(int(visit_id))]}.")
    return updated


def interactive(visits, statuses, flags, status_path):
    menu = ("\n1) Show schedules  2) Show problems  3) Mark Done/Late  "
            "4) Daily summary  5) Quit")
    while True:
        print(menu)
        choice = input("Choose: ").strip()
        if choice == "1":
            print_schedule(visits, statuses, flags)
        elif choice == "2":
            print_flags(visits, flags)
        elif choice == "3":
            visit_id = input("Visit id: ").strip()
            status = input("Status (Done / Late / Pending): ").strip()
            statuses = mark(visits, statuses, status_path, visit_id, status)
        elif choice == "4":
            print_summary(visits, statuses, flags)
        elif choice == "5":
            return
        else:
            print("Please enter 1-5.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Field Visit Planner")
    parser.add_argument("--file", default=os.path.join(HERE, "visits.json"))
    parser.add_argument("--status", default=os.path.join(HERE, "status.json"))
    parser.add_argument("--added", default=os.path.join(HERE, "added_visits.json"))
    parser.add_argument("command", nargs="?",
                        choices=["schedule", "flags", "mark", "summary", "reset"])
    parser.add_argument("args", nargs="*")
    opts = parser.parse_args(argv)

    try:
        visits = planner.load_visits(opts.file) + load_added(opts.added)
    except (OSError, ValueError) as e:
        print(f"Could not load visits: {e}")
        return 1
    statuses = load_statuses(opts.status)
    flags = planner.analyse(visits)

    if opts.command is None:
        interactive(visits, statuses, flags, opts.status)
    elif opts.command == "schedule":
        print_schedule(visits, statuses, flags)
    elif opts.command == "flags":
        print_flags(visits, flags)
    elif opts.command == "summary":
        print_summary(visits, statuses, flags)
    elif opts.command == "reset":
        save_statuses(opts.status, {})
        print("All marks cleared.")
    elif opts.command == "mark":
        if len(opts.args) != 2 or not opts.args[0].isdigit():
            print("Usage: python cli.py mark <visit id> <Done|Late|Pending>")
            return 1
        mark(visits, statuses, opts.status, opts.args[0], opts.args[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
