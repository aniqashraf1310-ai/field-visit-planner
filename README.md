# Field Visit Planner

A small tool that reads a list of client visits, shows each staff member's
schedule, and flags problems: overlapping visits, not enough travel time
between cities, and invalid records. Staff can mark visits as Done or Late
and see a short summary for each day.

It is written in Python 3 using only the standard library, so there is
nothing to install. There is a command-line version (the main deliverable)
and an optional web page (bonus).

## How to run it

You need Python 3.8 or newer (`python --version`). On macOS/Linux you may
need to type `python3` instead of `python`.

```bash
cd field-visit-planner

# Command line
python cli.py                 # interactive menu
python cli.py schedule        # every staff member's schedule, sorted by start time
python cli.py flags           # only the visits that have a problem
python cli.py mark 3 done     # mark visit 3 as Done (also: late, pending)
python cli.py summary         # per-day totals: total, done, late, flagged
python cli.py reset           # clear all Done/Late marks

# Use a different visit file
python cli.py schedule --file my_visits.json

# Web page (bonus)
python web.py                 # then open http://localhost:8000

# Tests
python -m unittest -v
```

Done/Late marks are saved to `status.json` so they are remembered between
runs, and the CLI and web page share the same file. The original
`visits.json` is never changed.

## What it finds in the sample data

| Visit | Problem | Why |
|---|---|---|
| 1 and 2 (Ali) | Overlap | Visit 1 runs 09:00–10:30, visit 2 starts at 10:00 |
| 3 (Ali) | Travel | Visit 2 ends in Ipoh at 11:00, visit 3 starts in Kampar at 11:30: only 30 min |
| 7 (Ravi) | Invalid | Ends on 8 Dec, which is before it starts on 9 Dec (looks like a typo) |

Not flagged on purpose: Mei Ling's visits 4 and 5 are back to back
(10:00 end, 10:00 start) in the same city, which is not an overlap, and she
has 3 hours to get from Kuala Lumpur to Shah Alam.

## Design decisions

- **`planner.py` holds all the logic as pure functions** (no printing, no
  file writes). `cli.py` and `web.py` are thin layers on top. This made the
  logic easy to test and let the web page reuse it without copying code.
- **Overlap** means `next.start < previous.end`. Touching visits
  (end == start) are allowed. Every pair is checked, not just neighbours,
  because one long visit can overlap several later ones. The loop stops
  early once a later visit starts after the current one ends, since the
  list is sorted.
- **Travel** compares each visit with the next one for the same person.
  If the cities differ (case and extra spaces ignored) and the gap is under
  60 minutes, the *later* visit is flagged, because that's the one the staff
  member would arrive late to. Exactly 60 minutes is OK.
- **Invalid records** (missing or empty fields, bad id, duplicate id, date
  not in `YYYY-MM-DD HH:MM` format, impossible dates like 30 Feb, end not
  after start) are flagged and then left out of the overlap and travel
  checks, because their times can't be trusted. They still appear in the
  schedule so nobody loses track of them.
- **Days** in the summary are based on the visit's start date. A record
  with no readable start date goes under "Unknown date".
- **Flagged** in the summary counts visits with at least one flag, so a
  visit with two problems is counted once.

## Files

| File | What it does |
|---|---|
| `visits.json` | The visit list from the assessment |
| `planner.py` | Loading, validation, overlap/travel checks, summary |
| `cli.py` | Command-line interface and interactive menu |
| `web.py`, `index.html` | Optional web page using the same logic |
| `test_planner.py` | 24 unit tests |

## Time

<!-- TODO (fill in yourself, honestly): -->
- Estimated before starting: **TODO**
- Actual time: **TODO**

## AI tools I used

<!-- TODO: edit so this matches what you actually did -->
- **Claude (Claude Code)**: reading the brief, planning the structure,
  writing the first version of the code and tests, and reviewing edge cases.
- **TODO**: any other tool you used, and for what.

## My 3 most useful prompts

<!-- TODO: copy in 3 prompts you actually wrote in your chat history -->
1. TODO
2. TODO
3. TODO

## One thing the AI got wrong

<!-- TODO: describe a real one from your own session. An example of the
     kind of thing to look for: the first version of print_schedule looked
     up each visit's position with visits.index(visit), which compares
     dictionaries by value, so two identical records would get the same
     key. It was changed to look up by object identity instead. -->
TODO

## How I checked the AI's code works

- **Unit tests** (`python -m unittest -v`, 24 tests): the exact expected
  flags for the sample data, plus edge cases such as exactly 60 vs 59
  minutes, touching visits, one long visit overlapping two others,
  impossible dates, duplicate ids, input in random order, and Done/Late
  being saved between runs.
- **Worked the sample data out by hand first** (the table above) and
  compared it with the program's output.
- **Ran every CLI command** including bad input (`mark 99 done`,
  `mark 1 finished`) to check the error messages.
- **Opened the web page** and clicked Done/Late to check the summary
  updates.
- TODO: anything else you did yourself.

## What I would improve with more time

- Real travel times between cities (e.g. Ipoh to Kampar is ~30 min but
  Ipoh to Penang is ~2 hours) instead of one fixed 60-minute rule.
- Let users fix an invalid record or add a visit from the app instead of
  editing the JSON file.
- Use a small database (SQLite) instead of JSON files, so several people
  can update statuses at the same time safely.
- Time zones, and visits that run past midnight.
- Login, so only the right staff can mark their own visits.
- Automatic Late detection by comparing with the actual check-in time.
