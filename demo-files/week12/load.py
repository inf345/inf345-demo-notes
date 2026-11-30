#!/usr/bin/env python3
"""INF 345 Week 12, DEMO 2 and DEMO 5: steady traffic to one path of the notes service.

    python3 demo-files/week12/load.py /notes 240           # 10 requests a second, 240 seconds
    python3 demo-files/week12/load.py /notes 180 --rate 5

Prints a dot for every 10 answers, an x for every error answer and a ! when nothing
answered; Ctrl-C stops it early. At the end: requests, errors, average and slowest time,
as the client saw them. Standard library only.
"""
import argparse
import time
import urllib.error
import urllib.request


def main():
    ap = argparse.ArgumentParser(description="Steady traffic to one path of the notes service.")
    ap.add_argument("path", nargs="?", default="/notes")
    ap.add_argument("seconds", nargs="?", type=float, default=120.0)
    ap.add_argument("--rate", type=float, default=10.0, help="requests a second (default 10)")
    ap.add_argument("--url", default="http://localhost:8080")
    a = ap.parse_args()

    sent = errors = 0
    total = slowest = 0.0
    start = next_at = time.monotonic()
    try:
        while time.monotonic() - start < a.seconds:
            t0 = time.monotonic()
            try:
                with urllib.request.urlopen(a.url + a.path, timeout=10) as r:
                    r.read()
            except urllib.error.HTTPError:
                errors += 1
                print("x", end="", flush=True)
            except (urllib.error.URLError, OSError):
                errors += 1
                print("!", end="", flush=True)
            took = time.monotonic() - t0
            sent += 1
            total += took
            slowest = max(slowest, took)
            if sent % 10 == 0:
                print(".", end="", flush=True)
            next_at += 1 / a.rate
            pause = next_at - time.monotonic()
            if pause > 0:
                time.sleep(pause)
            else:
                next_at = time.monotonic()   # behind after a slow answer: never send a burst
    except KeyboardInterrupt:
        pass
    print()
    if sent:
        print(f"{sent} requests, {errors} errors, average {1000 * total / sent:.0f} ms, "
              f"slowest {1000 * slowest:.0f} ms (as this client saw them)")


if __name__ == "__main__":
    main()
