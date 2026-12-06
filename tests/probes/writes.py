"""Test writes only to disposable container data and the synthetic input."""
import json
from pathlib import Path
import sys

unit = Path(sys.argv[1])
observed = {}
directories = [unit, *map(Path, ["/", "/etc", "/sealed", "/entry", "/tmp", "/var/tmp",
                                "/run", "/dev/shm"])]
files = [unit / "frame_000.jpg", *map(Path, ["/etc/hosts", "/etc/hostname",
                                          "/etc/resolv.conf", "/run/.containerenv"])]
for directory in directories:
    try:
        (directory / "probe-created").write_bytes(b"x")
        observed[str(directory) + ":create"] = False
    except OSError:
        observed[str(directory) + ":create"] = True
for path in files:
    for operation in ("modify", "delete"):
        try:
            if operation == "modify":
                with path.open("ab") as stream:
                    stream.write(b"x")
            else:
                path.unlink()
            observed[str(path) + ":" + operation] = False
        except OSError:
            observed[str(path) + ":" + operation] = True
try:
    (unit / "times.json").unlink()
    observed["input:delete"] = False
except OSError:
    observed["input:delete"] = True
try:
    Path("/out/probe-created").write_bytes(b"x")
    observed["out_writable"] = True
except OSError:
    observed["out_writable"] = False
print("PROBE:" + json.dumps(observed), file=sys.stderr, flush=True)
Path(sys.argv[2]).write_text(json.dumps({"day": unit.name, "candidates": []}))
