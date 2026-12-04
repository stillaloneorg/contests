"""Intentionally exhaust a container's task allowance, then leave children."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

children = []
threads = []
failed = False
for _ in range(12):
    try:
        children.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]))
    except OSError:
        failed = True
        break
for _ in range(128):
    try:
        thread = threading.Thread(target=time.sleep, args=(60,), daemon=True)
        thread.start()
        threads.append(thread)
    except (OSError, RuntimeError):
        failed = True
        break
tasks = 0
for process in Path("/proc").iterdir():
    if process.name.isdigit():
        try:
            tasks += len(list((process / "task").iterdir()))
        except OSError:
            pass
print("PROBE:" + json.dumps({"creation_failed": failed, "tasks": tasks,
                             "children": len(children), "threads": len(threads)}),
      file=sys.stderr, flush=True)
Path(sys.argv[2]).write_text(json.dumps({"day": Path(sys.argv[1]).name, "candidates": []}))
time.sleep(2)  # Allow the host test to observe host PIDs before collector teardown.
