"""Field Visit Planner: optional web page (bonus).

Run:  python web.py   then open http://localhost:8000
Uses only the Python standard library. It reuses planner.py for every
check, and shares status.json with the command-line version.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

import cli
import planner

HERE = os.path.dirname(os.path.abspath(__file__))
VISITS_FILE = os.path.join(HERE, "visits.json")
STATUS_FILE = os.path.join(HERE, "status.json")
PORT = 8000


def build_state():
    """Everything the page needs, as one JSON-friendly dict."""
    visits = planner.load_visits(VISITS_FILE)
    statuses = cli.load_statuses(STATUS_FILE)
    flags = planner.analyse(visits)
    position = {id(v): i for i, v in enumerate(visits)}
    staff = []
    for name, items in planner.schedules_by_staff(visits).items():
        rows = []
        for v in items:
            key = planner.visit_key(v, position[id(v)])
            rows.append({**v, "status": statuses.get(str(key), "Pending"),
                         "flags": flags.get(key, [])})
        staff.append({"name": name, "visits": rows})
    return {"staff": staff,
            "summary": planner.daily_summary(visits, statuses, flags)}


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
            self.end_headers()
            self.wfile.write(data)
        elif self.path == "/api/state":
            self.send_json(200, build_state())
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/api/mark":
            return self.send_json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            visits = planner.load_visits(VISITS_FILE)
            statuses = planner.set_status(cli.load_statuses(STATUS_FILE), visits,
                                          int(body.get("id")), str(body.get("status", "")))
        except (ValueError, TypeError) as e:
            return self.send_json(400, {"error": str(e)})
        cli.save_statuses(STATUS_FILE, statuses)
        self.send_json(200, build_state())

    def log_message(self, *args):
        pass  # keep the terminal quiet


if __name__ == "__main__":
    print(f"Field Visit Planner running at http://localhost:{PORT}  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
