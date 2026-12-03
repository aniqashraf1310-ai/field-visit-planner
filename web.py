"""Field Visit Planner: interactive web page (bonus).

Run:  python web.py   then open http://127.0.0.1:8000
Uses only the Python standard library. Every rule (validation, overlap,
travel, summary) comes from planner.py; this file only reads and saves
files and passes data to and from the page.

Files it uses:
  visits.json        the original visit list (never changed)
  added_visits.json  visits added from the page (created when needed)
  status.json        Done / Late marks (shared with cli.py)
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cli
import planner

HERE = os.path.dirname(os.path.abspath(__file__))
VISITS_FILE = os.path.join(HERE, "visits.json")
ADDED_FILE = os.path.join(HERE, "added_visits.json")
STATUS_FILE = os.path.join(HERE, "status.json")
PORT = 8000
MAX_BODY_BYTES = 10_000  # a form is tiny; refuse anything bigger

# The server handles each browser connection in its own thread (see the
# bottom of this file). This lock makes sure only one action at a time reads
# and writes the JSON files, so two quick clicks can't overwrite each other.
FILE_LOCK = threading.Lock()


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def all_visits():
    """The original visits followed by the ones added from the page."""
    return planner.load_visits(VISITS_FILE) + cli.load_added(ADDED_FILE)


def build_state():
    """Everything the page needs, as one JSON-friendly dict."""
    visits = all_visits()
    added_ids = {v.get("id") for v in cli.load_added(ADDED_FILE)}
    statuses = cli.load_statuses(STATUS_FILE)
    flags = planner.analyse(visits)
    position = {id(v): i for i, v in enumerate(visits)}

    staff = []
    for name, items in planner.schedules_by_staff(visits).items():
        rows = []
        for v in items:
            key = planner.visit_key(v, position[id(v)])
            rows.append({
                **v,
                "day": planner.day_of(v),
                "status": statuses.get(str(key), "Pending"),
                "added": v.get("id") in added_ids,
                # Send the kind with each message, so the page never has to
                # work it out itself.
                "flags": [{"kind": planner.flag_kind(m), "message": m}
                          for m in flags.get(key, [])],
            })
        staff.append({"name": name, "visits": rows})

    return {"staff": staff,
            "summary": planner.daily_summary(visits, statuses, flags),
            "help": planner.FLAG_HELP,
            "statuses": list(planner.VALID_STATUSES)}


# --- Actions. Each takes the JSON body sent by the page and returns the new
# --- state. A ValueError becomes a 400 error shown on the page.

def mark_visit(body):
    statuses = planner.set_status(cli.load_statuses(STATUS_FILE), all_visits(),
                                  int(body.get("id")), str(body.get("status", "")))
    cli.save_statuses(STATUS_FILE, statuses)
    return build_state()


def add_visit(body):
    visit, problems = planner.make_visit(body, all_visits())
    if problems:
        raise ValueError("; ".join(problems))
    added = cli.load_added(ADDED_FILE)
    added.append(visit)
    save_json(ADDED_FILE, added)
    state = build_state()
    state["new_id"] = visit["id"]  # so the page can highlight the new row
    return state


def remove_visit(body):
    """Remove a visit that was added from the page (originals can't be removed)."""
    visit_id = int(body.get("id"))
    added = cli.load_added(ADDED_FILE)
    remaining = [v for v in added if v.get("id") != visit_id]
    if len(remaining) == len(added):
        raise ValueError("Only visits added from this page can be removed")
    save_json(ADDED_FILE, remaining)
    statuses = cli.load_statuses(STATUS_FILE)
    statuses.pop(str(visit_id), None)  # forget its Done/Late mark too
    cli.save_statuses(STATUS_FILE, statuses)
    return build_state()


def reset_marks(body):
    cli.save_statuses(STATUS_FILE, {})
    return build_state()


ACTIONS = {
    "/api/mark": mark_visit,
    "/api/add": add_visit,
    "/api/remove": remove_visit,
    "/api/reset": reset_marks,
}


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif self.path == "/api/state":
            with FILE_LOCK:
                state = build_state()
            self.send_json(200, state)
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        action = ACTIONS.get(self.path)
        if action is None:
            return self.send_json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY_BYTES:
                raise ValueError("Request is too large")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object")
            with FILE_LOCK:
                state = action(body)
        except (ValueError, TypeError) as e:
            return self.send_json(400, {"error": str(e)})
        self.send_json(200, state)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def make_server(port=PORT):
    """ThreadingHTTPServer, not HTTPServer: browsers open extra connections
    in advance and leave them idle. A one-at-a-time server waits on such an
    idle connection, so the page took seconds to load. With threads, each
    connection gets its own thread and nothing waits."""
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    # 127.0.0.1 rather than "localhost": on Windows, localhost can try IPv6
    # first, which this server doesn't listen on, and that adds a delay.
    print(f"Field Visit Planner running at http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    make_server().serve_forever()
