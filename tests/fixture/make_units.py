"""Deterministic public, synthetic units. No downloaded or hidden images."""
from pathlib import Path
import sys

# Also runnable by absolute script path from the repository root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.helpers import make_unit, zero_times


def make_units(directory):
    directory = Path(directory)
    # u01: one bright plant, u02: a known-object overlay, u03: empty.
    plant = {str(i): [100.0 + i, 140.0] for i in range(8)}
    overlay = {str(i): [300.0 + i, 220.0] for i in range(12)}
    make_unit(directory / "u01", 12, 101, [plant])
    make_unit(directory / "u02", 12, 102, [overlay])
    make_unit(directory / "u03", 12, 103)
    zero_times(directory)


if __name__ == "__main__":
    make_units(sys.argv[1])
