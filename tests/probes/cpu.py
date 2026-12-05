"""Outlive the five-second test allowance with four busy threads."""
import json
import sys
import threading


def spin():
    while True:
        pass


print("PROBE:" + json.dumps({"threads_requested": 4}), file=sys.stderr, flush=True)
for _ in range(3):
    threading.Thread(target=spin, daemon=True).start()
spin()
