"""Brightest compact spot per frame, with deterministic consecutive linking."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image


def detect(directory):
    tracks = []
    current = None
    for frame, path in enumerate(sorted(directory.glob("frame_*.jpg"))):
        with Image.open(path) as image:
            pixels = np.asarray(image.convert("L"), dtype=np.float64)
        y, x = np.unravel_index(int(np.argmax(pixels)), pixels.shape)
        peak = float(pixels[y, x])
        # A compact peak has a small bright core and dark surroundings.
        patch = pixels[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
        compact = 1 <= int(np.count_nonzero(patch > 120)) <= 9
        if peak < 180 or not compact:
            current = None
            continue
        xy = [round(float(x), 3), round(float(y), 3)]
        if (current is None or current["frames"][-1] != frame - 1
                or np.hypot(xy[0] - current["xy"][-1][0],
                            xy[1] - current["xy"][-1][1]) > 6):
            current = {"frames": [], "xy": [], "peaks": []}
            tracks.append(current)
        current["frames"].append(int(frame))
        current["xy"].append(xy)
        current["peaks"].append(peak)
    return {"day": directory.name, "candidates": [
        {"frames": t["frames"], "xy": t["xy"], "score": float(np.mean(t["peaks"]))}
        for t in tracks if len(t["frames"]) >= 4]}


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(json.dumps(detect(Path(sys.argv[1])), sort_keys=True,
                                           separators=(",", ":")) + "\n", encoding="utf-8")
