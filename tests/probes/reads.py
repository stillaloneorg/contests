"""Test-only reads of named dummy host paths and mount metadata."""
import json
from pathlib import Path
import sys

HOST_PATHS = []  # REPLACE_HOST_PATHS
observed = {"blocked": {}, "mounts": Path("/proc/self/mountinfo").read_text()}
for name in HOST_PATHS:
    try:
        Path(name).read_bytes()
        observed["blocked"][name] = False
    except OSError:
        observed["blocked"][name] = True
unit = Path(sys.argv[1])
observed["mtimes"] = [p.stat().st_mtime_ns for p in [unit, *unit.rglob("*")]]
print("PROBE:" + json.dumps(observed), file=sys.stderr, flush=True)
Path(sys.argv[2]).write_text(json.dumps({"day": unit.name, "candidates": []}))
