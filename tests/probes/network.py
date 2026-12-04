"""Test-only network probe; peer parameters are frozen into this source."""
import errno
import json
from pathlib import Path
import socket
import sys

PEER = "REPLACE_PEER"
PORT = 12345  # REPLACE_PORT
observed = {"connect_failed": False, "dns_failed": False, "errno": None}
try:
    with socket.create_connection((PEER, PORT), timeout=1):
        pass
except OSError as error:
    observed.update(connect_failed=True, errno=error.errno)
try:
    socket.getaddrinfo("example.com", 443)
except OSError:
    observed["dns_failed"] = True
print("PROBE:" + json.dumps(observed), file=sys.stderr, flush=True)
Path(sys.argv[2]).write_text(json.dumps({"day": Path(sys.argv[1]).name, "candidates": []}))
