# Field Visit Planner

A small tool that reads a list of client visits, shows each staff member's
schedule, and flags problems: overlapping visits, not enough travel time
between cities, and invalid records. Staff can mark visits as Done or Late
and see a short summary for each day.

It is written in Python 3 using only the standard library, so there is
nothing to install. There is a command-line version (the main deliverable)
and an optional interactive web page (bonus).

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
python web.py                 # then open http://127.0.0.1:8000  (Ctrl+C to stop)

# Tests
python -m unittest -v
```

Done/Late marks are saved to `status.json` so they are remembered between
runs, and the CLI and web page share the same file. Visits added on the web
page are saved to `added_visits.json`, which the CLI also reads. The
original `visits.json` is never changed.

## The web page

![The interactive web page](docs/web-page.png)

- **Summary cards** at the top count Visits, Done, Late, Pending and Need
  attention. Click a card to show only those visits (click Visits to show
  all again).
- **Filters:** pick a person, pick a date, or type in the search box
  (client, city, person or visit number). The cards, timeline and lists all
  follow the filters. "Clear filters" resets them.
- **Timeline:** one line per person for each day, with a bar per visit.
  Visits that overlap are drawn on separate tracks, so a double booking is
  easy to see. Problem visits have an orange border. Click a bar to jump to
  that visit in the list.
- **Problem chips:** each problem shows as a chip (Double-booked, Not
  enough travel time, Bad record). Click it to open a short explanation,
  the exact message, and how to fix it.
- **Done / Late / Pending switch** on every row. The change is saved right
  away, everything on the page updates, and a message at the bottom has an
  **Undo** button.
- **Add visit:** a form for person, client, city, date, start and end. The
  server checks it with the same `planner.validate_visit` rules as the
  file, so a bad visit (for example, ending before it starts) is refused
  with the reason. A good visit is saved and then goes through the normal
  overlap and travel checks, so if it clashes with another visit it shows
  up straight away in orange. Added visits have an ADDED tag and a Remove
  link. Original visits can't be removed.
- **Reset marks** clears every Done/Late mark (with Undo).

The page works on a phone screen too.

**Look and feel:** a teal-green gradient banner with slowly floating
shapes, a different colour for each summary card, a colour for each
person (used on the timeline and in the lists), striped orange bars for
problem visits, chunky buttons that "press in" when clicked, and a
progress bar for each day in the summary. Animations are switched off for
anyone who has turned off motion in their computer's settings
(`prefers-reduced-motion`). Everything is plain CSS inside `index.html`,
with no images, fonts or libraries to download.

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
  The web page's flag explanations (`FLAG_HELP`) and the checks for a new
  visit (`make_visit`) are also in `planner.py`, so the browser code never
  has its own copy of a rule.
- **Overlap** means `next.start < previous.end`. Touching visits
  (end == start) are allowed. Every pair is checked, not just neighbours,
  because one long visit can overlap several later ones. The loop stops
  early once a later visit starts after the current one ends, since the
  list is sorted.
- **Travel** compares each visit with the next one for the same person.
  If the cities differ (case and extra spaces ignored) and the gap is under
  60 minutes, the *later* visit is flagged, because that's the one the staff
  member would arrive late to. Exactly 60 minutes is OK. If the next visit
  starts *before* the previous one ends, that is already an overlap, so it
  is not also reported as "-30 minutes" of travel.
- **Invalid records** (missing or empty fields, bad id, duplicate id, date
  not in `YYYY-MM-DD HH:MM` format, impossible dates like 30 Feb, end not
  after start) are flagged and then left out of the overlap and travel
  checks, because their times can't be trusted. They still appear in the
  schedule so nobody loses track of them.
- **Days** in the summary are based on the visit's start date. A record
  with no readable start date goes under "Unknown date".
- **Flagged** in the summary counts visits with at least one flag, so a
  visit with two problems is counted once.
- **Added visits are kept in their own file** (`added_visits.json`) rather
  than written into `visits.json`, so the original data is never changed
  and deleting that file undoes every addition. A new visit gets the next
  free id (biggest id + 1).
- **The web server handles each connection in its own thread**
  (`ThreadingHTTPServer`). Browsers open spare connections and leave them
  idle; the basic one-at-a-time `HTTPServer` waited on those, which made
  the page slow to load. A lock makes sure only one request reads or
  writes the JSON files at a time. The address printed is `127.0.0.1`
  rather than `localhost`, because on Windows `localhost` can try IPv6
  first and add a delay.
- **The browser only checks that the form boxes are filled in.** The real
  checks happen on the server in `planner.py`, so there is one set of rules
  and nobody can get around it by changing the page.

## Files

| File | What it does |
|---|---|
| `visits.json` | The visit list from the assessment |
| `planner.py` | Loading, validation, overlap/travel checks, summary |
| `cli.py` | Command-line interface and interactive menu |
| `web.py` | Small web server: sends data to the page, saves marks and added visits |
| `index.html` | The interactive page (HTML, CSS and JavaScript in one file) |
| `test_planner.py` | 32 unit tests |
| `docs/test-results.png` | Screenshot of the tests passing |
| `docs/web-page.png` | Screenshot of the web page |
| `status.json`, `added_visits.json` | Created when you use the app; not in Git |

## Time

- **Estimated before starting:** about 2 hours, the time suggested in the brief.
- **Actual time:** about 30 minutes to get a working, tested version on
  GitHub (started around 6:20 p.m. and pushed around 6:50 p.m. Malaysia
  time on 3 December), plus extra time afterwards to read through the code
  and fill in this README.

It took much less than estimated because Claude wrote the first full
version of the code and tests, and my time went into running it,
pushing it and reviewing it.

## AI tools I used

- **Claude:** reading the brief and summarising the tasks, planning the
  structure, writing the code, tests and README, and explaining how the
  code works.
- **Claude:** step-by-step guidance for pushing the project to GitHub
  from VS Code.
- **Claude:** making the web page interactive (summary cards, filters,
  timeline, problem explanations, Done/Late with Undo, and the add-visit
  form), plus the tests for it.
- **VS Code and Git:** running the program and tests, and pushing the code.

## My 3 most useful prompts

1. "Lets work on this, help me to complete all the task" (with the
   assessment PDF attached). This gave Claude the full brief, so it could
   plan all four parts at once.
2. "provide me as a zip file first then we push it manually on github,
   assist me step by step". This got me the code as a zip I could run
   first, and then a guided push that I did myself.
3. "Complete all the task left for me and provide it to me and let me
   review it". This made Claude finish the remaining parts and hand them
   back to me for review, instead of submitting anything for me.

## One thing the AI got wrong

Claude's first draft of this README said I had "worked the sample data
out by hand first" to check the results. I hadn't done that. When I
described to Claude how I had actually tested the app, the draft didn't
match, so we removed the claim. The lesson is to read everything the AI
writes about *me*, not just the code, because it can describe work I
didn't do.

## How I checked the AI's code works

- **Unit tests:** I ran `python -m unittest -v`. The 32 tests cover the
  expected flags for the sample data, plus edge cases such as exactly 60
  vs 59 minutes between cities, back-to-back visits, one long visit
  overlapping two others, impossible dates, duplicate ids, input in
  random order, and Done/Late being saved between runs.
  All 32 tests passed on my own computer (Windows, VS Code terminal):

  ![All 32 unit tests passing](docs/test-results.png)

  The tests are in five groups:
  - **SampleDataTests (7):** run the real `visits.json` and check the
    exact answers: visits 1 and 2 overlap, visit 3 has only 30 min to
    reach Kampar, visit 7 is invalid, and nothing else is flagged. They
    also check the schedule is sorted and the daily summary counts.
  - **ValidationTests (7):** feed in bad records (wrong date format,
    30 February, missing or empty fields, duplicate ids, a visit that ends
    when it starts) and check each one is flagged as INVALID, and that
    invalid records are not used in the overlap check.
  - **OverlapAndTravelTests (7):** edge cases for the two scheduling
    rules: exactly 60 min is fine but 59 min is flagged, one long visit
    can overlap two others, different staff never clash, "Ipoh" and
    " ipoh " count as the same city, file order doesn't matter, and an
    overlap in another city is not also reported as negative travel time.
  - **StatusTests (4):** marking Done/Late works in any letter case,
    unknown statuses and visit ids are rejected, and a mark is saved to
    `status.json` so it is remembered next time. (That last test prints
    "Visit 1 marked as Late." in the output, which is expected.)
  - **WebPageTests (7):** every flag type has an explanation, new ids
    are biggest + 1, a good new visit is saved (and `visits.json` is not
    touched), bad ones are refused, a new visit that clashes is flagged
    as an overlap, only added visits can be removed, and the server
    still answers while another connection sits idle. These tests use
    temporary files, so they never change your real data.

- **Ran the commands myself:** `schedule`, `flags`, `mark` and `summary`,
  and checked the output against the table at the top of this README
  (visits 1 and 2 overlap, visit 3 has only 30 minutes of travel, and
  visit 7 is invalid).
- **Opened the web page** several times, clicked Done and Late, and
  checked that the daily summary updated.

## What I would improve with more time

- Real travel times between cities (e.g. Ipoh to Kampar is ~30 min but
  Ipoh to Penang is ~2 hours) instead of one fixed 60-minute rule.
- Let users edit an existing visit (for example, to fix an invalid record)
  from the web page instead of editing the JSON file.
- Use a small database (SQLite) instead of JSON files, so several people
  can update statuses at the same time safely.
- Time zones, and visits that run past midnight.
- Login, so only the right staff can mark their own visits.
- Automatic Late detection by comparing with the actual check-in time.
