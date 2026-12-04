## Why

Row 32 opens detector contests to volunteers, and its first public kit is radio pulses (M072), which Fred gave its own change before the launch rehearsal (P205, 311.1a). Row 31 (`add-contest-scorer`, approved, not built) fixes the sealed-scorer contract around one private kit, solar M061; it leaves the candidate format, the data source and the round size to each kit. The M072 fact sheet settled the data (CHIME/FRB Catalog 2, CC BY 4.0, about 54 GB), measured three units end to end and showed that injected pulse trains are recovered with NumPy alone [measured: `05-fact-sheets/batch3-radio/sheets/M072.md`, sections 2, 8, 9]. Its fix run showed what a sealed run must keep away from an entry: with the public originals, cross-correlation identifies the host burst of every sanitised unit, 40 of 40 [measured: `05-fact-sheets/batch3-radio/fixes/M072-fix-report.md`, section 3]. Each kit measures and fixes its own round size (311.2a), and when a champion fails on a new set, challengers are compared with this kit's incumbent (311.4a).

## What Changes

- **One public kit, `radio-m072`**, in `kits/radio-m072/`, built to row 31's kit contract (`MANIFEST`, `kit.sha256`, `kit.json`, reviewed incumbent) and row 32's public kit fields (`summary`, `match_rule_text`, `bin_labels`, `limit_labels`, `round_units`, the practice loader and the injection tool).
- **Data source.** CHIME/FRB Catalog 2, release `20251231`, DOI 10.11570/25.0066, served anonymously by CADC under CC BY 4.0: one total-intensity dynamic spectrum per burst, 16,384 channels × 162 samples of 0.983 ms, median 11.2 MB [measured]. A unit is one burst's spectrum. Nothing from the source is committed.
- **Unit format.** One file, `data.npy`: float32, 1,024 channels × 162 samples, each channel normalised to median 0 and robust σ 1, masked channels NaN, no names, times or attributes; 663,680 bytes [measured on one unit]. One packing operation makes every unit, adds low noise from the unit's seed (private for hidden units) so that no unit equals a pack of its public original, and plants the train before a last normalisation, so planted and plant-free units share their format and channel statistics.
- **What is planted.** At most one artificial pulse train per unit: 4 to 8 identical Gaussian pulses at a strictly constant period, with a residual dispersion, in real CHIME data; nothing else is planted (Answer 1, P256). The distribution of width, period, residual dispersion measure and signal-to-noise is published in `kit.json` and `plants.py`, with the rules "at most one train per unit" and "at least as many plant-free units as planted". Which units hold a train, and how many, stay private until the round is scored; the published plant count then reveals how many.
- **Candidate format and match rule.** A candidate is `{"t_ms": [...], "score": x}`: the train's pulse arrival times at the top of the band. A plant is recovered when one candidate of 4 to 8 times puts at least 4 of them within 1.5 ms of its pulses and misses with at most one. Every candidate costs half a recovery: score R − 0.5 × C, with R the plants recovered and C the candidates over the round (Answer 2, P255). The validator, the matcher and the score read the format and the cost rule from `kit.json`; solar keeps row 31's rule, R − 0.5 × C ÷ U.
- **Incumbent.** A train search adapted from the fact sheet's `unit.py` T1 test: dedispersion trials over the published residual range, boxcar widths of 1 to 4 samples, peaks above 4 σ, 4 to 8 equally spaced peaks; at most one candidate per unit. Reviewed before its first run.
- **Practice set.** 200 public plant-free units listed in `practice.jsonl` (URL, bytes, SHA-256), fetched from CADC and packed by `practice.py` at no cost (Answer 3, P255), which also plants practice trains at a public seed (row 32, D-5).
- **Limits:** 30 s of wall time and 1 GiB of memory per unit, one CPU (Answer 4, P255). Their fit to the 2012 scoring machine is estimated until the calibration (tasks 6.1, 6.2).
- **Round size.** `roundsize.py` measures, on the practice set with row 31's bootstrap, the smallest of 50, 100, 150 and 200 units at which a challenger that recovers 25% more plants than the champion, with some losses, wins in at least 80% of trials; the result is frozen as `round_units` with its machine hours.

Not built here: any change to the sealed run, the review, the record or the bootstrap method (row 31); rounds, standings, practice scheduling or publication (row 32); any copy of the source data or of practice units (Answer 3); Catalog 1, the baseband release or the Breakthrough Listen files; frequency combs or non-ν⁻² sweeps as plants (a later round may add them).

## What Fred should know

- **Rights check (owner step, task 2.2).** The CHIME/FRB data is CC BY 4.0 by CADC's own statement and asks for a citation; the incumbent adapts a script the project's agent wrote for the M072 fact sheet. You confirm both before the build adapts anything.
- **Download and storage.** Nothing is bought. A round is probably 200 units [estimated, design D-10; measured at build]: about 2.4 GB of originals [estimated: 53.76 GB ÷ 4,535 files × 200], fetched in about 12 minutes to 4 hours (CADC served 0.17 to 3.2 MB/s in our fetches) [measured rates], and about 0.13 GB of packed units [arithmetic: 663,680 bytes measured on one unit × 200]. The practice set is about 2.4 GB of originals, fetched once on each machine that builds it.
- **Machine time** on the 2012 MacBook Pro: about 7 to 15 minutes per program for 200 units, and as much again for replay [estimated: a prototype incumbent took 0.3 s per unit on an Apple M1 including Python start, scaled by 3 to 5, plus 1 to 3 s of container start per unit; not measured on the scoring machine]. The worst case a program can force is 200 × 30 s = 100 minutes, 3.3 hours with replay. Calibrating the kit once takes the practice download and about 15 minutes of runs on that machine [estimated, design D-13].
- **Your hands per round:** nothing beyond row 32's runbook (20 to 30 minutes a week and 10 to 15 per entry [row 32's estimate]); the draw's download runs unattended. Once: the rights check (about 20 minutes) and the calibration run (about an hour of hands) [estimated].
- **Courtesy to CADC.** CADC says its collections "are not intended for general public use" [read, fact sheet section 2]. Entrants fetch the practice units from it through `practice.py`, which pauses between files (Answer 3).

## Capabilities

### New Capabilities

- `radio-pulses-kit`: the M072 kit's unit format, packing and planting path, plant distribution, train candidate format and match rule, incumbent, practice set, limits, round-size measurement and hidden draw.

### Modified Capabilities

- `contest-scoring` (row 31's, approved, not yet in `openspec/specs/`): one added requirement, the candidate format, cost rule and source taken from the kit, with solar's rules unchanged. Written as ADDED because the capability is not archived; when row 31 archives first, this delta becomes a modification of its frozen-kit, private-preparation, validation and score requirements, scoped by kit.

## Impact

- **New files (build):** `kits/radio-m072/` (`RULES.md`, `kit.json`, `source.py`, `pack.py`, `plants.py`, `practice.py`, `practice.jsonl`, `roundsize.py`, `requirements-host.lock`, `incumbent/detect.py`, `incumbent/review.json`, `MANIFEST`); `scorer/formats.py`; `tests/test_radio_kit.py`, `tests/fixture/radio/`.
- **Edited at build:** `scorer/validate.py`, `scorer/score.py` and `scorer/prepare.py` (read the candidate format, cost rule and source interface from the kit, D-8); `docs/scorer-runbook.md` (the radio draw and calibration); `LICENSE-CONTENT.md` (CHIME/FRB attribution); `README.md`, `CLAUDE.md` and `AGENTS.md` (identical: where kits live); `docs/decisions.md`.
- **Not touched:** `sealed/` (the trusted image needs no new package), the site, `index`, hosting, Cloudflare.
- **Depends on:** row 31's build (scorer, sealed run, runbook) and its measurement of the scoring machine (task 2.4); row 32 reads the kit at a pinned commit.
- **Outside the repository (Fred):** the rights check; the calibration run on the scoring machine.
