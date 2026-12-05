# Kit solar-m061: rules

This kit scores programs that find faint moving dots in SOHO LASCO C3 coronagraph images. The kit is frozen: its fingerprint `kit.sha256` is the SHA-256 of `MANIFEST`, which lists the SHA-256 of every release file. Any change to a file changes the fingerprint.

## Units

A unit is one folder of 512 × 512 grey JPEG frames named `frame_000.jpg`, `frame_001.jpg` and so on, in time order, with `times.json` giving each frame's time in hours from the first frame. The label area (rows 480 to 511, columns 0 to 189) is blanked. Every frame is re-encoded at JPEG quality 95. A scoring unit is one whole day of at least 50 frames that is not a practice day and not one of the `excluded_days` in `kit.json`.

Practice units are the five 50-frame blocks listed in `practice.jsonl`. They carry no dots. `practice.py` fetches their frames, checks each SHA-256, packs them and checks every packed file against `practice.sha256`, so a rebuild gives the same bytes on any machine or refuses. `inject.py` adds dots drawn from the published distribution to a copy of a practice unit.

## Hidden set

The hidden set is drawn after every entry to be scored on it has been reviewed and frozen. At least as many units are plant-free as planted. Nothing more about the make-up is published: the planted share and the number of dots per planted unit are chosen privately at each draw. Dots follow the distribution in `plants.py`. Dots also keep 15 px from every known planet position in the frames they share.

## Entry

An entry is one UTF-8 file `detect.py` of at most 262,144 bytes. It is run as `python detect.py DAYDIR OUT.json` with Python 3.12, NumPy, SciPy and Pillow at the versions in `sealed/requirements.lock`, and the standard library. It must be deterministic. It runs with one CPU, no network and the limits in `kit.json`: 300 s wall time per unit, 3 GiB (3,221,225,472 bytes) of memory including its scratch, 4 tasks, 64 MiB (67,108,864 bytes) of scratch, 1 MiB (1,048,576 bytes) of result and 522 bytes of log. The log is everything the entry writes to standard output and standard error together; more than 522 bytes of log voids the entry.

`OUT.json` is one JSON object with exactly two fields: `day`, the unit folder's name, and `candidates`, a list. Each candidate has exactly `frames` (increasing distinct frame indices), `xy` (one `[x, y]` pixel pair per frame, 0 ≤ x, y < 512) and `score` (a finite number). Any other field, a missing or malformed result, or a breach of a limit voids the entry.

## Score

A candidate with at least 3 positions within 8.0 px of one known planet track in the same frames is set aside. It neither recovers a dot nor counts as a candidate.

A dot is recovered when at least one remaining candidate has at least min(5, length − 1) positions within 2.0 px of it in the same frames. Each dot counts once.

Score = R − 0.5 × C / U, where R is the number of dots recovered over all units, C the number of remaining candidates over all units and U the number of units, plant-free units included. Units: dots and candidates are counts; the score is in recovered dots.

Recoveries are also reported by brightness (2–3, 3–4, 4–6 σ of the frame-to-frame noise), length (5–7, 8–10, 11–15 frames), speed (below 5, 5 to 20, 20 px/h and above) and shape (curved, straight).

## Champion

A challenger replaces the champion only when the lower bound of the two-sided 95% paired bootstrap interval of its score difference over units is above zero: 10,000 resamples with seed 31, bounds taken by nearest rank.
