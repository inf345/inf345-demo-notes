"""The notes service - INF 345 demo repository.

Week 12: GET /metrics for Prometheus, and one JSON log line per request on stdout.

DEMO-ONLY switches - the lecture turns them on with environment variables; all are off
unless set (Week 12 demos.md):
    SLOW_EVERY=50 SLOW_SECONDS=2   every 50th request to /notes waits 2 seconds   DEMO 2
    BAD_USER_LABEL=1               counts /notes views BY USER - wrong on purpose DEMO 3
    FAIL_EVERY=3                   every 3rd request to /notes answers 500        DEMO 5
"""
import itertools
import json
import os
import signal
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               disable_created_metrics, generate_latest)

disable_created_metrics()          # no *_created lines: less to read in the lecture

NOTES = ["alpha", "beta", "gamma", "delta"]

# A label's values must come from a small, fixed set: the routes this service has.
# Anything else - /favicon.ico, /notes/42, a scanner's /wp-admin - becomes "unmatched".
ROUTES = {"/", "/healthz", "/notes", "/metrics"}

REQUESTS = Counter("http_requests_total", "Requests served, by method, route and status code.",
                   ["method", "route", "code"])
DURATION = Histogram("http_request_duration_seconds", "Time to answer a request, in seconds.",
                     ["method", "route"])

SLOW_EVERY = int(os.environ.get("SLOW_EVERY") or 0)
SLOW_SECONDS = float(os.environ.get("SLOW_SECONDS") or 2)
FAIL_EVERY = int(os.environ.get("FAIL_EVERY") or 0)
BAD_USER_LABEL = os.environ.get("BAD_USER_LABEL") == "1"
if BAD_USER_LABEL:
    # DEMO 3 ONLY - WRONG ON PURPOSE: a label with a user id makes one series per user.
    NOTES_VIEWS = Counter("notes_views_total", "DEMO 3 ONLY: views of /notes, by user.", ["user"])
NOTES_SEEN = itertools.count(1)    # numbers the /notes requests, for the demo switches


# Many requests are answered at once (threads). print() writes the text and the newline
# separately, so two threads can mix their lines. One write per line, one thread at a time.
LOG_LOCK = threading.Lock()


def log(level, msg, **fields):
    """One JSON object per line, on stdout - Docker and Kubernetes collect it."""
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    line = {"time": now, "level": level, "msg": msg}
    line.update(fields)
    text = json.dumps(line) + "\n"
    with LOG_LOCK:
        sys.stdout.write(text)
        sys.stdout.flush()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.perf_counter()
        url = urllib.parse.urlsplit(self.path)
        path = url.path            # without ?query - or every query string becomes a new route
        code, body, ctype = 404, b"not found", "text/plain"
        if path == "/healthz":
            code, body = 200, b"ok"
        elif path == "/":
            # GREETING comes from the environment - in Kubernetes, from the ConfigMap.
            greeting = os.environ.get("GREETING", "hello")
            code, body = 200, f"{greeting} from the notes service".encode()
        elif path == "/notes":
            code, body = self._notes(url.query)
        elif path == "/metrics":
            code, body, ctype = 200, generate_latest(), CONTENT_TYPE_LATEST
        self._send(code, body, ctype)

        seconds = time.perf_counter() - start
        route = path if path in ROUTES else "unmatched"
        REQUESTS.labels("GET", route, str(code)).inc()
        DURATION.labels("GET", route).observe(seconds)
        log("error" if code >= 500 else "info", "request", method="GET", route=route,
            status=code, duration_s=round(seconds, 4))

    def _notes(self, query):
        n = next(NOTES_SEEN)
        if SLOW_EVERY and n % SLOW_EVERY == 0:
            time.sleep(SLOW_SECONDS)                       # DEMO 2
        if BAD_USER_LABEL:
            user = urllib.parse.parse_qs(query).get("user", ["anonymous"])[0]
            NOTES_VIEWS.labels(user=user).inc()           # DEMO 3 - never do this
        if FAIL_EVERY and n % FAIL_EVERY == 0:
            return 500, b"internal error"                 # DEMO 5
        return 200, str(len(NOTES)).encode()

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass                       # the JSON line above replaces the default access log


def make_server(port):
    # Threads: one slow request (DEMO 2) must not hold up the others, or the probes.
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


if __name__ == "__main__":
    # docker stop and Kubernetes send SIGTERM. As PID 1, Python ignores it
    # unless we handle it, and the container is killed 10 seconds later.
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))
    srv = make_server(int(os.environ.get("PORT", "8080")))
    host, port = srv.server_address[:2]
    log("info", "listening", address=f"{host}:{port}")
    # Say WHETHER the secret is there - never log the secret itself.
    log("info", "settings", api_key="set" if os.environ.get("API_KEY") else "missing")
    srv.serve_forever()
