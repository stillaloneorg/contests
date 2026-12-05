"""Touch more than the 256 MiB test allowance without writing a result."""
import json
import sys
import time

print("PROBE:" + json.dumps({"allocation_started": True}), file=sys.stderr, flush=True)
blocks = []
while len(blocks) < 64:
    blocks.append(bytearray(8 * 1024 * 1024))
# If the cap is broken, bound the probe itself at 512 MiB and let wall time
# expose the wrong failure status without exhausting the test host.
time.sleep(60)
