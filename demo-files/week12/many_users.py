#!/usr/bin/env python3
"""INF 345 Week 12, DEMO 3: N different users each call /notes once.

    python3 demo-files/week12/many_users.py 5000        # /notes?user=1 ... /notes?user=5000

With BAD_USER_LABEL=1 the service makes one new time series per user. 8 threads; standard
library only.
"""
import argparse
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def main():
    ap = argparse.ArgumentParser(description="N different users each call /notes once.")
    ap.add_argument("users", nargs="?", type=int, default=5000)
    ap.add_argument("--url", default="http://localhost:8080")
    a = ap.parse_args()

    def call(i):
        try:
            with urllib.request.urlopen(f"{a.url}/notes?user={i}", timeout=10) as r:
                r.read()
            return 0
        except (urllib.error.URLError, OSError):
            return 1

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        errors = sum(pool.map(call, range(1, a.users + 1)))
    print(f"{a.users} different users called /notes once each, {errors} errors, "
          f"in {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
