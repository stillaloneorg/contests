## Context

Row 31 designs one sealed scorer and one private kit (solar M061); row 32 opens public contests and names this kit as the first (311.1a). This change adds the second kit to row 31's contract. `contests` holds row 31's approved proposal at `feat/add-contest-scorer` 31c11fe, with no code. The facts below were read or measured on 2026-12-04.

| Fact | Where | Consequence here |
| --- | --- | --- |
| The planning material defines the radio idea in one fact sheet and one fix run: CHIME/FRB Catalog 1 and 2, with Breakthrough Listen as an option; GO as a detector contest (145a). Searched `08-brainstorm/` and `12-plan/` for "radio", "pulse", "FRB", "CHIME", "Breakthrough Listen" and "filterbank": the hits point to the sheet (`contest-engine.md` item 2: "synthetic plants already pass, the data is small (37 GB pilot), entries are cheap"; decisions 126, 143, 145 in `decisions-2026-11-28.md`; rows 32 and 34 in `plan-draft.md`); "filterbank" occurs nowhere. | `05-fact-sheets/batch3-radio/sheets/M072.md`, `fixes/M072-fix-report.md` | The data source is settled by the sheet, not an open question. |
| Catalog 2: release `20251231`, DOI 10.11570/25.0066, 4,539 events, 4,536 with a dynamic spectrum; each `<TNS>_stokesi_dynamic_spectrum.h5` holds `data` 16,384 × 162 float32 (dedispersed), `good_freq`, `index_map/freqs`, `index_map/times`, a fitted `model`, absolute `times`, and attributes including `burst_parameters_json` with the DM and arrival time. Files: 53.76 GB, median 11.2 MB, p90 14.3 MB, max 147.4 MB. | Sheet sections 2, 7, artefacts `counts.txt`, `header_FRB20210427C_c2.txt` [measured 2026-11-29] | Catalog 2 is the source: 4,536 bursts against Catalog 1's 535, a 159 ms window that holds a train (Catalog 1's `wfall` is 19 samples), and a median file of 11.2 MB against Catalog 1's 33.9 MB [measured: sheet sections 6, 7]. Only `data`, `good_freq` and the two index maps are read. Shapes of files other than the one read are not verified. |
| On 2026-12-04 the same file, `FRB20210427C`, answered anonymously after three redirects with 10,112,081 bytes and SHA-256 `276b2e92…089c6c`, equal to the sheet's; the transfer took 59 s (0.17 MB/s; the sheet's fetch of it took 9.6 s). The DOI resolves to CADC's landing page. | `curl` [measured, author's run] | The address held over five days; download rates of 0.17 (this fetch) to 3.2 MB/s (sheet section 2) [measured] are planned for. |
| Licence: "Data deposited into the CADC archive are public domain and made available under the Creative Commons License CC BY 4.0"; the CHIME page asks users to cite the catalogue paper. CADC also says its collections "are not intended for general public use". The HDF5 attributes and listings carry uploader and contact names. | Sheet sections 3, 16 [read 2026-11-29] | Fred's rights check (task 2.2); attribution in `RULES.md` and `LICENSE-CONTENT.md`; the packer copies no attribute. Entrants fetch practice data from CADC with a pause between files (Answer 3). |
| The fix run, on 20 Catalog 1 hosts cropped to 19 samples under a common mask: with the public originals cached, a 2-D cross-correlation identified the host of every sanitised unit (40 of 40); from catalogue features alone the true host ranked 228th of 536 (median). | Fix report section 3 [measured] | Identification needs host data; recovering a plant by subtraction needs the original's own noise (about 10.6 MB per host [arithmetic: 16,384 × 162 × 4 bytes]), which no entry can carry (D-12). Units need no noise re-draw. |
| `unit.py` (about 150 lines, NumPy and h5py) recovered 4-pulse trains at 0.5 σ per channel per sample (`amp` 1) in 3 of 3 hosts and at 0.15 σ (`amp` 0.3) in 1 of 1; CPU 0.24 to 3.5 s per unit at full resolution. The first comb test raised a false alarm on a real burst. | Sheet sections 8, 9; artefacts `unit_results_summary.txt`; `unit.py` [measured] | The incumbent adapts its T1 path (D-6). Only trains are planted (Answer 1). |
| Catalog 2 has 340 events with more than one sub-burst and 35 with 4 or more (max 9). | Artefacts `counts.txt` [measured] | Natural multi-component bursts are the main false-alarm class; they stay in the units and cost a candidate that flags them. |
| A prototype on `FRB20210427C` (Python 3.9, NumPy 2.0.2, Apple M1): packing to 1,024 channels 0.09 CPU-s; packed unit 663,680 bytes; 725 of 1,024 channels good; a train search with 31 dedispersion trials and 4 widths 0.03 to 0.05 CPU-s per unit, missing a 5-pulse train at per-pulse S/N 5 and finding it at 8 and 12 with the right times and residual DM 0.75 against 0.8; Python start with NumPy and the load 0.21 to 0.30 s (`/usr/bin/time`, three runs); peak memory 117 MB including h5py. | Throwaway script, output not committed [measured, author's run] | Figures for the unit format, the S/N range and the time estimates (D-13). Not a test of the kit. |
| Row 32 requires from each public kit `summary`, `match_rule_text`, `bin_labels`, `limit_labels`, `round_units`, the practice loader and the injection tool; practice sets are built on the scoring machine with plants from the kit's injection tool at the round's public `practice_seed`; practice scores are live while round 1 is announced (313a); the kit names the public real-data source for real-data batches; up to 20 machine-hours a week are planned. | Site `origin/feat/add-contest-rounds`, design D-2, D-4, D-5, Risks | D-2, D-7, D-9, task 6.2. |
| Row 31 D-6 and D-7 fix one candidate format (`frames`, `xy`, 512-pixel bounds) and score R − λ × C ÷ U; D-4 draws SOHO frames inside `prepare.py`; Answer 3 freezes limits at twice the incumbent's measured maxima, with wall time kept at its published 300 s; Answer 8 keeps solar's plants per unit private. | `contests` `feat/add-contest-scorer`, design | D-8 and a `contest-scoring` delta take the format, cost rule and source from the kit; Answers 1, 2 and 4. |
| The scoring machine is a 2012 MacBook Pro with 8 GB of RAM running Omarchy (Ivy Bridge, x86-64-v2); not yet measured (row 31 task 2.4, P240). | Row 31 D-14; board P84, P240 | Every machine figure here is estimated and marked. |

Planning sources read: the fact sheet, its verification and fix report with their artefacts; `08-brainstorm/contest-engine.md`, `decisions-2026-11-28.md` (126, 143, 145, 149); `12-plan/plan-draft.md`, the row 31 and row 32 prompts; row 31's approved change; row 32's approved design; board decisions P84, P85, P155, P203, P205, P207, P240 to P242, P250.

## Goals / Non-Goals

Goals: a public kit an entrant can practise on in an afternoon; a hidden set made only on the scoring machine after the freeze, from data no entry can reach; units that differ only by the planted signal; a match rule and plant distribution a reader can check; a round size measured, not guessed; nothing private in any repository.

Non-goals: changes to the sealed run, the review gate, `result.v1`, replay or the bootstrap method (row 31); rounds, practice scheduling, standings and publication (row 32); any copy of CHIME data or of practice units (Answer 3); the checking stage's hidden items (the fix run's synthetic recipe belongs there).

Left out to keep the change small: Catalog 1 (535 bursts, 19-sample window), the baseband release (370 GB) and the 21 Breakthrough Listen files (licence open); frequency combs and non-ν⁻² sweeps as plants (a later round may add them); more than one train per unit; any rule keeping plants away from the natural burst (overlap is rare and costs every entrant alike); a record of which hosts earlier rounds used (plants are fresh each round and hosts are never published); a per-kit trusted image; a measurement of host identification on packed units (it yields no plant without the original's noise, D-12).

## Decisions

### D-1. Layout

```
kits/radio-m072/   RULES.md kit.json source.py pack.py plants.py practice.py practice.jsonl
                   roundsize.py requirements-host.lock incumbent/detect.py incumbent/review.json MANIFEST
scorer/            formats.py (new); validate.py score.py prepare.py (read the kit, D-8)
tests/             test_radio_kit.py fixture/radio/
```

Row 31's stack: Python 3.12, `python -m unittest`. Entries and the incumbent use only NumPy, SciPy and the standard library from row 31's trusted image; `data.npy` loads with `numpy.load(..., allow_pickle=False)`, so the image gains no package. Reading HDF5 needs h5py on the host only: `requirements-host.lock` pins it with hashes for the host virtual environment of `source.py`, `pack.py` and `practice.py`. `roundsize.py`, like the scorer, uses the standard library only.

### D-2. The kit and `kit.json`

`MANIFEST` and `kit.sha256` exactly as row 31 D-2. `kit.json` adds, beside row 31's fields:

- `source`: `{"name": "CHIME/FRB Catalog 2", "release": "20251231", "doi": "10.11570/25.0066", "licence": "CC BY 4.0", "url_pattern": ".../25.0066/data/dynamic_spectra/data/<TNS>_stokesi_dynamic_spectrum.h5"}`; row 32 uses it as the real-data source.
- `unit_format`: one file `data.npy`, float32, shape [1024, 162], C order; channel c centred at 800.0 − 0.390625 × c MHz; sample i covers [i × 0.98304, (i + 1) × 0.98304) ms, so the window is 159.25248 ms [grid and sample time measured on the one file read, author's run; `pack.py` checks every file against them, D-3 step 1]; masked channels NaN.
- `candidate_format`: `"train"`; `cost`: `"per_candidate"`, λ = 0.5, so the score is R − 0.5 × C (Answer 2); `overlay`: null; `match`: at least 4 pulses hit within 1.5 ms, at most one time missing.
- `plants`: the distribution of D-4, verbatim; `planted_rule`: "at least as many plant-free units as planted; at most one train per unit" (Answer 1).
- `bins` (D-5); `bootstrap`: row 31's method, B = 10,000, seed 72; `round_units`, `round_power` and `round_hours` (D-10); `practice`: list file, 50 units for practice scoring, planted share 0.5; `limits` (D-9).
- Row 32's public fields: `summary` "Find artificial pulse trains in real CHIME/FRB radio data."; `match_rule_text` "A train counts as found when one candidate gives at least 4 of its pulse times within 1.5 ms and at most one time that matches no pulse."; `bin_labels`; `limit_labels`. These words are dry kit text, shown to Fred in the pull request.

### D-3. Packing and planting in one operation (`source.py`, `pack.py`)

`source.py` lists eligible bursts (Catalog 2 events with a dynamic spectrum, from the CANFAR listing), fetches one file with a pause between files, and returns URL, bytes and SHA-256.

`pack.py ORIGINAL OUTDIR --seed SEED [--plant TRUTH]` is the only path from an original to a unit, for practice, hidden sets and real-data batches alike:

1. Read `data`, `good_freq`, `index_map/freqs` and `index_map/times` only; put frequency in descending order. Refuse (reason code, the burst leaves the pool) a file whose shape is not 16,384 × 162, whose sample time differs from 0.98304 ms by more than 0.1%, or whose 16-channel means of `index_map/freqs` differ from 800.0 − 0.390625 × c MHz by more than 0.01 MHz (both tolerances this proposal's choice: well above float rounding, well below one sample or one coarse channel).
2. Set channels outside `good_freq` to NaN; average each 16 adjacent channels ignoring NaN (a coarse channel with no good fine channel is NaN; averaging 16 also removes the 16-channel upchannelisation ripple [sheet section 8]). Refuse a file with fewer than 256 good coarse channels (a quarter of the band; this proposal's choice).
3. Scale each coarse channel by its median and 1.4826 × its median absolute deviation over the 162 samples (a zero deviation makes the channel NaN), in float64.
4. Add white Gaussian noise of σ 0.1 to every good sample, drawn from the seed, planted or not, so that no unit equals what anyone can pack from the public original [σ this proposal's choice: it lowers a train's S/N by about 0.5%, arithmetic: 1 − 1 ÷ √1.01]. With `--plant`, also add one train drawn by `plants.py` from the seed (D-4), in those scaled units.
5. Normalise again, planted or not: subtract each channel's median and divide by 1.4826 × its median absolute deviation. Every unit therefore has every good channel at median 0 and scaled deviation 1, so neither statistic tells planted from plant-free.
6. Cast once to float32 and write `data.npy`. No name, time, DM, model, mask list or attribute is written; the masked rows are the host's own. With `--plant`, write the truth to the file `TRUTH` names; nothing is printed or logged.

Practice and hidden preparation call this same function; the same original, seed and code give the same bytes.

### D-4. What is planted (`plants.py`)

At most one train per planted unit, drawn from a NumPy `Generator(PCG64(seed))`:

| Parameter | Draw | Basis |
| --- | --- | --- |
| Pulses n | integer, uniform 4 to 8 | T1 needs 4 [sheet section 1]; 8 keeps the train inside the window |
| Width (FWHM) | uniform 1 to 4 ms; Gaussian profile | 1 to 4 samples, the incumbent's boxcars |
| Period P | uniform from max(4 ms, 2 × FWHM) to min(25 ms, 100 ms ÷ (n − 1)) | Pulses never overlap; P ≥ 4 ms > 2 × 1.5 ms keeps the match unambiguous; the train spans at most 100 ms; 25 ms keeps a 4-pulse train within 75 ms, so short and long trains share the window [this proposal's choice] |
| Residual DM δ | uniform 0 to 1.5 pc cm⁻³; delay 4.148808 ms × δ × ((ν/GHz)⁻² − 0.8⁻²) | Up to 29.095 ms at 400.390625 MHz for δ = 1.5 [arithmetic]; units are already dedispersed at the burst's DM, so an artificial train at another DM shows a residual sweep |
| S/N per pulse | log-uniform 5 to 20 | The prototype missed 5 and found 8 [measured, author's run, one host]; 20 is plainly visible |
| First pulse t₁ | uniform from 5 ms to 159.25248 − 5 − (n − 1) × P − delay(δ, 400.390625 MHz) ms | Every pulse centre at every channel lies at least 5 ms (about 2.9 profile σ at the widest) inside the window; worst case 5 + 100 + 29.1 + 5 = 139.1 ms |

Pulse k arrives at the top channel (800.0 MHz) at t₁ + k × P, and at channel c later by the δ delay. The value added at channel c and sample i is A × exp(−½((tᵢ − t_k,c)/s)²), tᵢ = (i + 0.5) × 0.98304 ms, s = FWHM ÷ 2.3548, on good channels only, identical for every pulse. The S/N is nominal, in channel-σ units under a white-noise convention: A = S/N ÷ √(N_good × s × √π ÷ 0.98304 ms), the amplitude at which one continuous pulse summed over the N_good good channels has energy S/N². The sampled energy of a pulse varies a little with its sub-sample phase, and real noise is not white; the nominal value is what the bins use. The added noise and the final normalisation (D-3 steps 4 and 5) change A by the small shift of each channel's median and deviation, about 0.5%. The key holds, per planted unit, `{t_ms: [top-channel arrival times], n, fwhm_ms, period_ms, dm, snr, amplitude}`.

### D-5. Candidates, match and bins (`scorer/formats.py`)

- **Candidate** (`train`): an object with exactly `t_ms` and `score`; `t_ms` a list of 4 to 8 finite numbers (a train has 4 to 8 pulses), strictly increasing, each 0 ≤ t < 159.25248; `score` finite. The result object keeps row 31's `{"day", "candidates"}`; `day` holds the unit name. Every other check of row 31 D-6 applies (bytes, UTF-8, duplicate keys, non-finite numbers, unknown fields, reason codes and schema paths).
- **Match.** A time *hits* a pulse when it lies within 1.5 ms (inclusive) of the pulse's top-channel arrival time; since P ≥ 4 ms > 2 × 1.5 ms, a time hits at most one pulse. A plant is recovered when one candidate's times hit at least 4 different pulses of it and at most one of the candidate's times hits none. Each plant counts once; every candidate counts against the score, matched or not. The length cap and the one-miss rule stop a candidate from covering the window with many times or matching a train at half its period.
- **Bins** (`recovered/of`): S/N per pulse [5, 8), [8, 12), [12, 20]; pulses 4–5, 6–8; residual DM [0, 0.5), [0.5, 1.5]; width [1, 2), [2, 4] ms.

### D-6. Incumbent (`incumbent/detect.py`)

The T1 path of the fact sheet's `unit.py`, adapted after Fred's rights check: zero the NaN channels; for δ from 0 to 1.5 in steps of 0.05, shift each channel by its rounded delay to the top channel and sum; for boxcars of 1 to 4 samples, take local peaks above 4 robust σ; keep runs of 4 to 8 consecutive peaks whose spacings differ by at most one sample; output the run with the highest summed peak σ as one candidate (times = peak sample centres), or an empty list. Deterministic, single-threaded, NumPy only, no note field. Reviewed on the operator's Mac like any entry (row 31 D-3) before its first run anywhere, tests included, and again whenever its bytes change.

### D-7. Practice set (`practice.jsonl`, `practice.py`)

200 Catalog 2 bursts chosen by a fixed public rule: the eligible events (unique `tns_name` with a listed dynamic spectrum) sorted by (`mjd_400`, `tns_name`); for i = 0 to 199 take index ⌊(i + 0.5) × N ÷ 200⌋, and when that burst is refused by `pack.py` or already taken, the next untaken index after it. Each line: unit name `pNNN`, URL, bytes, SHA-256. `practice.py [--count K] [--seed S] CACHE OUTDIR` fetches the first K originals not already in `CACHE` (default 50), checks each digest, and packs each with `pack.py` at a seed derived from S and the unit name (S = 0 without `--seed`); with `--seed`, a seeded shuffle picks half the K units and packs those with `--plant`, writing the truth beside the units (practice truth is public). This is row 32's injection tool: an entrant reruns it with another seed from the cached originals. No data is committed. These 200 bursts never enter a hidden set. Practice units contain natural bursts; a candidate on one costs as anywhere else.

### D-8. What the scorer reads from the kit

Row 31's scorer is not built; its build, or this change's if it comes later, takes three things from `kit.json` instead of fixing them (the `contest-scoring` delta of this change):

- `candidate_format` → `scorer/formats.py`: `track` (row 31 D-6 and D-7, solar) or `train` (D-5). Each format supplies its candidate check, its match and its bins. A `kit.json` without the field, as solar's, is `track`.
- `cost` → `per_unit_mean` (R − λ × C ÷ U, solar, with C the candidates left after the overlay) or `per_candidate` (R − λ × C). Without the field, `per_unit_mean`. The bootstrap of row 31 D-8 uses the same expression per resample.
- The source → when the kit has `source.py`, `prepare.py draw` calls it (list, fetch) with the kit's `pack.py` and `plants.py`; `overlay` null skips the overlay. Without it, row 31's SOHO draw, unchanged.

So solar's `kit.json` and fingerprint stay as row 31 builds them. Row 31 also forbids a plants-per-unit count in any kit and takes the range of plants per planted unit as a private argument of the draw; a kit with its own `pack.py` instead publishes its maximum (radio: one) and packs by its own path, while solar keeps the private range.

Everything else in `prepare.py`, `run.py`, `result.v1` and replay is unchanged. When row 31 is archived first, this change's archive turns the delta into a modification of row 31's frozen-kit, private-preparation, validation and score requirements, scoped by kit.

### D-9. Limits and fit to the scoring machine

Limits in `kit.json`, as Fred answered (Answer 4); the calibration on the scoring machine checks that they fit, and every figure for that machine is estimated until it:

| Limit | Value | Basis |
| --- | --- | --- |
| `cpus` | 1.0 | Row 31 rule; Answer 4 |
| `wall_seconds` | 30 per unit | The incumbent should take 1 to 1.5 s there [estimated: 0.3 s on an M1 × 3 to 5]; 30 s leaves 20 times that for heavier searches and caps a 200-unit program at 100 minutes (Answer 4) |
| `memory` | 1 GiB | Prototype peak 117 MB with h5py [measured, author's run]; 1 GiB is an eighth of the machine (Answer 4); solar's is 3 GiB (row 31 D-5) |
| `tasks` | 32 | Row 31 |
| `scratch_bytes`, `result_bytes`, `log_bytes`, `entry_bytes` | 64 MiB, 1 MiB, 1 MiB, 256 KiB | Row 31 |

Calibration: the incumbent on the 200 practice units in the sealed run on the scoring machine; record per-unit wall, CPU, peak memory, peak tasks, result and log bytes. If the incumbent's longest unit exceeds 20 s (two thirds of 30 s), stop and ask Fred, as row 31 D-14 does for 300 s.

### D-10. Round size (311.2a; `roundsize.py`)

1. In the sealed run on the build VM, run the reviewed incumbent on each of the 200 practice units twice: plant-free, and with one train at the public seed 72 (400 runs). Record per unit and variant r (0 or 1) and c.
2. For U in 50, 100, 150, 200, make 100 trial sets with `random.Random(72)`: U distinct practice units, half of them taking their planted run.
3. In each trial set, the challenger keeps each of the incumbent's recoveries with probability 0.95 and the champion with probability 0.76, independently, both with the incumbent's candidates: the challenger recovers 25% more, with some losses. Run row 31 D-8's bootstrap with the kit's cost and seed.
4. `round_units` is the smallest U at which the conclusion is `replaces` in at least 80 of 100 trial sets; if none, 200 and the power reached. `kit.json` records `round_units`, `round_power` and `round_hours` (D-13), by the pull request that freezes the limits (task 6.2).

Both reference programs share the incumbent's candidates, so λ cancels in their difference; the measurement sizes the round for recovery differences, and candidate differences add to them. r and c do not depend on the machine unless row 31 D-14's code-path check finds a difference, so the VM serves. Estimate: about 180 units if the incumbent recovers 60% of plants, so 200 on the grid [estimated: normal approximation, per planted unit +1 with probability 0.137, −1 with 0.023]. At U = 200 every trial set uses all 200 practice units, so trials vary only by planting and thinning. The power holds for half planted; a round with fewer planted units has less.

### D-11. Hidden draw (scoring machine only)

Row 31 D-4 with this kit's source: after `freeze.json`, a fresh 128-bit seed; the eligible pool (listed Catalog 2 bursts less the 200 practice bursts; at most 4,336 [measured counts], fewer after `pack.py` refusals) in a seeded shuffle; hosts taken in that order without replacement, a refused host replaced by the next; if the pool runs out before `round_units` units, the draw stops with reason `pool_exhausted` and writes nothing. The planted share is chosen privately, at most half, and exactly round(share × units) units are planted, a seeded sample of the accepted hosts; each unit is packed by D-3 at a seed derived from the draw seed, one train per planted unit with `--plant` and its truth into the key; names `uNN` come from a separate seeded shuffle, and every unit is written in one shuffled pass with one constant file time, so neither name nor order follows planting. Private and only on the removable drive: seed, key, the map from `uNN` to burst name and URL (the host map), originals. Packed units also go to the runner's folder. The planted share is secret until the round is scored: row 31's public `plants` and `units` reveal it afterwards, and each round draws a new one. Hosts may recur in later rounds with fresh plants; no host map is ever published. Row 34's restricted-material check adds "host map" to its list.

### D-12. Threat model additions

Row 31 D-11 holds. Specific to this kit:

| Attempt | Stopped by |
| --- | --- |
| Identify the host burst and subtract its public original (40 of 40 with cached originals, fix run) | No network; originals absent. A 256 KiB entry could hold a compact host fingerprint table (each unit keeps its host's mask), but naming the host gives no plant: subtraction needs the original's own noise, about 10.6 MB per host [arithmetic, as in Context], and 53.76 GB in all. The review flags data blobs |
| Read the burst's name, DM, time or fitted model, or the truth | `pack.py` writes only the normalised array, and the truth only to the file named (D-3); the packing test searches the unit's bytes and both output streams |
| Tell planted from plant-free by format or packing statistics | One code path ending in the same normalisation and cast (D-3 steps 5 and 6): identical `.npy` header and size, every good channel at median 0 and scaled deviation 1, constant file times; masks come from the host and planting does not change them; names and order do not follow planting (D-11). What remains is the train's own energy, which is the task |
| Label plant-free units by a digest table of plain packs of every public original (8 bytes × 4,536 = 36 KB [arithmetic], inside the 256 KiB entry cap) | Private noise in every unit (D-3 step 4): no hidden unit equals a pack made from its original. The review also flags data tables |
| Cover the window or a harmonic with one candidate | At most 8 times, at most one miss (D-5) |
| Tune to the set's make-up | Which units hold a train, and how many, are private until scored; "at most one train per unit" is public (Answer 1) |
| Learn hosts across rounds | Only aggregates are published (row 31 D-13); plants are fresh each round |

### D-13. Cost and the owner's time

Nothing is bought; nothing runs on Cloudflare. Per round of 200 units (D-10's estimate), all [estimated] unless marked:

- **Download:** about 2.4 GB of originals (53.76 GB summed over the 4,535 files whose sizes the listing gave, ÷ 4,535 × 200 [measured total]); 12 minutes at 3.2 MB/s to 3.9 hours at 0.17 MB/s (the sheet measured 0.43 to 3.2 MB/s in section 2, the author 0.17 MB/s on 2026-12-04).
- **Drive:** originals 2.4 GB on the drive only; packed units 0.13 GB (663,680 bytes × 200 [measured unit]) on the drive and again in the runner's folder on the internal disk, which holds no seed, key, host map or original; row 31's image archives come on top (about 0.4 GB per program, row 31 D-14). A 16 GB drive holds a round with its archives.
- **Machine:** per program 200 × 2 to 4.5 s = 7 to 15 minutes, replay as much again (container start 1 to 3 s, not measured anywhere; the entry 0.9 to 1.5 s); worst case 200 × 30 s = 100 minutes, 3.3 hours with replay. At row 32's 20 hours a week, after the champion and the kit incumbent (311.4a): about 40 to 90 typical challengers, or 4 worst-case ones. Practice scoring of one entry: 50 units, 2 to 4 minutes typical, 25 minutes at worst. Task 6.2 replaces these with measured figures.
- **Once:** the practice set (about 2.4 GB, 13 minutes to 4 hours at the measured rates) on the scoring machine and on the build VM; the calibration's 200 timed runs on the scoring machine, 7 to 15 minutes; the round-size runs (400) on the build VM, under 30 minutes; `roundsize.py` minutes [estimated: 400 bootstraps in pure Python].
- **Fred's hands:** the rights check, about 20 minutes; the calibration session, about an hour; per round nothing beyond row 32's runbook.

### D-14. Contradictions between sources, and how each ends

- Row 31 fixes the candidate format, the cost and the source in the scorer; this kit needs others: they move into `kit.json` (D-8, `contest-scoring` delta), solar unchanged.
- Departure, this kit only: row 31's Answer 3 keeps 300 s per whole day and freezes memory at twice the incumbent's peak; this kit's limits are 30 s and 1 GiB per unit, one CPU (Answer 4).
- Departure, this kit only: row 31's Answer 8 keeps solar's plants per unit private; here "at most one train per unit" is published, and the planted share is revealed by the plant count once the round is scored (Answer 1).
- Row 31 says practice days carry no plants; row 32 D-5 adds practice plants at a public seed: `practice.py --seed` serves both.
- The fact sheet's signature has four tests (trains, combs, sweeps, repeated morphology); this kit plants trains with a residual sweep only (Answer 1).
- 311.1a planned about 3.5 to 5 machine-hours to calibrate, from row 31's solar figures; this kit's estimate is the practice download plus 7 to 15 minutes of runs (D-13).
- Row 32 opens practice while round 1 is announced (313a); the kit's limits must be frozen before that, not only before round 1 (task 6.2).
- The result keeps the field name `day` for a unit that is not a day, so row 31's contract is unchanged.

## Risks

- Real CHIME data has heavy tails and natural multi-component bursts (35 of 4,539 with 4 or more sub-bursts); a detector that flags them pays for it. Accepted: that is the false-alarm class the contest is about.
- A plant overlapping the natural burst may be unrecoverable; it costs every entrant alike.
- Shape uniformity of Catalog 2 files is not verified (one file read); `pack.py` refuses others and both selection rules move on.
- CADC may object to entrants fetching practice data; the loader pauses between files and fetches 50 by default (Answer 3).
- The round size holds for half planted and a challenger with 25% more recoveries (D-10); smaller improvements or fewer planted units retain the champion more often.
- All machine figures are estimates until row 31's task 2.4 and this kit's calibration.
- The incumbent's recall on the published distribution is unknown until task 5.3; a weak incumbent raises the round size beyond the 200-unit grid, which then records the lower power.

## Rollback

Close the proposal PR. After a build: remove `kits/radio-m072/` and the format entry; row 32 has no public kit until another is approved.

## Open Questions for Fred

None open. Fred answered Questions 1 to 4 on 2026-12-04; the answers are below. The proposal itself awaits his approval (task 2.1).

## Answers

Fred, 2026-12-04; board decisions P255 and P256.

1. **What is planted, and what is published about it?** Answered 360.1a (P256): pulse trains only, at most one per unit. The rule "at most one train per unit" is public; which units hold a train, and how many, stay private until the round is scored, when the published plant count reveals how many (D-2, D-4, D-11, D-14).
2. **What does a false candidate cost?** Answered 360.2a (P255): half a recovery each; score R − 0.5 × C, with R the plants recovered and C the candidates over the round, matched or not. Solar keeps row 31's rule, R − 0.5 × C ÷ U (D-2, D-8).
3. **Where do entrants get practice data?** Answered 360.3a (P255): from CADC through `practice.py`, at no cost (D-7).
4. **Which limits per unit?** Answered 360.4a (P255): 30 s of wall time and 1 GiB of memory per unit, one CPU (D-9, D-14). The figures for the 2012 scoring machine stay estimated until the calibration (tasks 6.1, 6.2).

## Cross-review

One round each on 2026-12-04, read-only, with the change and its sources copied outside any repository. Astra read the first draft (commit `aaaacaa`); Grok's first run on that draft died at xAI's 300 s answer limit, so its one completed round read the draft revised after Astra (commit `830f401`). **Astra high** (`gpt-6.2-astra`, `codex-run`): "reject", 15 findings. **Grok** (`grok-run`, read-only, three files, closed questions): "approve with fixes", 9 findings. The author had found Astra's finding 1 before the reviews came back.

| # | Finding (Astra) | Decision | Reason and change |
| --- | --- | --- | --- |
| 1 | 64 times 3 ms apart cover the window; one candidate recovers every plant | Accepted | `t_ms` holds 4 to 8 times and at most one may miss; the half-period candidate and a 9-time list are in the scenario (D-5, spec) |
| 2 | Plant-free channels have median 0 and MAD 1 exactly; planted ones drift, a label without detection | Accepted | One packing operation plants before a last normalisation of every unit; the scenario checks median 0 and scaled MAD 1 on both (D-3, D-12, spec) |
| 3 | "Modified Capabilities: none" while the format, overlay, bins and cost change | Accepted | A `contest-scoring` delta: format, cost and source from the kit, solar unchanged, a two-unit test that tells the cost rules apart (D-8, spec, task 4.1.3). Written as ADDED because row 31's capability is not archived |
| 4 | One train per unit overrides Answer 8; published `plants` reveal the share; the seed search would hit public seeds | Accepted | Open Question 1 names the departure and says the share is revealed once scored; the tree search excludes only hidden-set seeds (D-11, task 5.5) |
| 5 | The incumbent runs in tests and on practice data before its review | Accepted | Review before its first run, tests included, renewed on any byte change; the recall check moved into the sealed run on the VM (D-6, tasks 3.3, 5.3) |
| 6 | Thinning only the champion makes every paired difference non-negative; 100 units already give about 86.5% | Accepted | Challenger and champion thinned independently (0.95, 0.76): 25% more recoveries with some losses; one planted variant per host, 400 runs; estimate now about 180, so 200 (D-10, spec) |
| 7 | The 40/40 and 228/536 figures come from Catalog 1 under a common mask; a fingerprint table fits in 256 KiB | Accepted in part | Context and D-12 now state the conditions and grant that a host may be named; naming it yields no plant without the original's noise. No identification measurement: it would not change the defence |
| 8 | The public injector starts from rounded `data.npy`; hidden planting starts in float64 | Accepted | `inject.py` removed; `pack.py --plant` is the one path for practice and hidden units; the loader scenario checks equality with the packing path (D-3, D-7, spec) |
| 9 | One amplitude cannot give every sampled pulse the same energy; matched-filter S/N assumes white noise | Accepted | A nominal amplitude from the continuous profile, stated as a white-noise convention; the test checks the formula, not sampled energy (D-4, spec) |
| 10 | 30 s departs from Answer 3's 300 s but only memory is asked; task 6.2 gates round 1 while practice opens first | Accepted | Open Question 4 now asks wall time and memory together; task 6.2 gates the announcement, practice included (D-9, D-14, task 6.2) |
| 11 | Weekly capacity ignores the champion and kit incumbent; eight worst-case programs fill the week | Accepted | D-13 counts challengers after both; task 6.2 states measured challenger capacity after replay and practice |
| 12 | Three mutations can survive their tests | Accepted | A hit at exactly 1.5 ms; the draw must return exactly the ten non-practice hosts; the round-size fixture wins exactly 80 (spec, tasks 4.1.1, 4.1.2, 5.1.1) |
| 13 | 4,336 counts files before checks; empty hosts; skips can repeat; no exhaustion outcome | Accepted | Pool "at most 4,336"; refusal under 256 good channels; both selection rules without repeats; `pool_exhausted` writes nothing (D-3, D-7, D-11, spec) |
| 14 | The frequency grid is assumed, not checked; the window is 159.25248 ms | Accepted | `pack.py` checks the coarse grid against the source; exact window used throughout; "pulse centre" stated (D-2 to D-5, spec) |
| 15 | Prototype figures lack their output; the 0.3 amplitude is misread | Accepted | Figures marked as the author's run with output not committed; the sheet's amplitudes corrected (0.5 σ at `amp` 1, 0.15 σ at `amp` 0.3) (Context) |

| # | Finding (Grok) | Decision | Reason and change |
| --- | --- | --- | --- |
| 1 | The cost-rule test can pass with a bootstrap that always divides by U | Accepted | Champion with no recoveries or candidates; the full-sample difference must be 0 under `track` and −1 under `train` (spec `contest-scoring`) |
| 2 | "At most 4" accepts a draw that plants nothing; refusal and originals unchecked | Accepted | Exactly round(share × units) planted; one fixture refused and replaced; originals only in the private store (D-11, spec) |
| 3 | No recovering candidate has a miss, so "at most one miss" could shrink to none | Accepted | A 5-time candidate with one miss recovers; one with two misses does not (spec) |
| 4 | Only the shape refusal is tested | Accepted | Sample time, channel grid and 255 good channels each refused with their own code (spec) |
| 5 | "Smallest" is untested when only one size reaches 80 | Accepted | Fixture: under 80 at 100, exactly 80 at 150, 90 at 200; keep probabilities named (spec) |
| 6 | "A seeded half" and the selection rule are unasserted | Accepted | Exactly half planted; the index rule checked on a 1,000-event fixture with a refusal (spec) |
| 7 | The 5 ms margin is 2.94 σ, not 3; 3.2 MB/s is not measured; 4,535 should be 4,536 | Accepted in part | Margin now "about 2.9 profile σ". 3.2 MB/s is the sheet's measured upper rate (section 2), now cited; 53.76 GB is summed over the 4,535 files whose sizes the listing gave, so 4,535 is the right divisor, now said (D-4, D-13) |
| 8 | The round-size grid is excess: freeze 200, drop `roundsize.py` | Rejected | Fred's 311.2a requires each kit to measure its round size with row 31's bootstrap; the estimate is not a measurement. Noted that λ cancels between the two reference programs (D-10) |
| 9 | Task 1.5 points to a matrix that does not exist | Accepted | This section; task 1.5 records both rounds |

Rejected: Grok 8, for the reason above. No second round with either reviewer: the fixes after each round were read by no other model.

### Re-read after the answers (2026-12-04)

One round each on the whole proposal with Fred's answers recorded, read-only, sources copied outside any repository. **Astra high** (`gpt-6.2-astra`, `codex-run`, account A) read commit `8fd0f91` plus the answers: "reject", 8 findings, 7 accepted, 1 rejected. **Grok high** (`grok-run`, read-only, one numbered bundle of the five change files and row 31's `contest-scoring` spec, closed questions) then read the text with Astra's fixes, so those fixes were read by a second model: "approve with fixes", 10 findings, all accepted; it found nothing under Q2 (telling planted from plant-free), Q3 (one candidate on many trains or the whole window), Q4 (solar unchanged) or Q7 (overengineering). Grok's fixes were read by no other model.

| # | Finding (Astra, re-read) | Decision | Reason and change |
| --- | --- | --- | --- |
| 1 | `pack.py --plant` prints the truth, so a hidden draw's log can hold pulse times and planted units | Accepted | The truth goes only to the file the caller names (the key, in the private store); the packing test checks both output streams are empty (D-3, D-12, spec) |
| 2 | A plant-free hidden unit equals the plain pack of its public original; a 36 KB digest table labels it inside the 256 KiB entry cap | Accepted | White noise of σ 0.1 from the unit's seed (private for hidden units) in every unit before the last normalisation; another seed gives other bytes (D-3, D-12, spec) |
| 3 | Solar's `kit.json` has no `candidate_format`, `cost` or `source.py`, so its path through the new dispatch is undefined | Accepted | Missing fields mean `track` and `per_unit_mean`; a kit without `source.py` uses row 31's draw; the cost test uses a kit with neither field (D-8, `contest-scoring` delta) |
| 4 | Row 31's frozen-kit and private-preparation requirements forbid a published plants-per-unit count, which Answer 1 publishes for radio | Accepted | The delta lets a kit with its own packing publish its maximum; solar keeps its private range; the archive note names those two requirements too (D-8, delta) |
| 5 | Nothing stops the draw planting the lowest unit numbers | Accepted | Planted units are a seeded sample of accepted hosts; names come from a separate seeded shuffle; the draw test compares two seeds (D-11, spec) |
| 6 | The cost test's full-sample difference does not exercise a resample | Accepted | The test asserts the interval's lower bound, −1 under solar's rule and −2 under radio's, which a resample that divides by U changes (delta) |
| 7 | The 30% recall gate, the 256-channel floor and the grid tolerances have no basis | Accepted | Each marked as this proposal's choice with its reason (D-3, task 5.3) |
| 8 | A mutation per scenario is excess work | Rejected | Nine one-line mutations take minutes and are the executor's contract, as in row 31; they show each test can fail |

| # | Finding (Grok, re-read) | Decision | Reason and change |
| --- | --- | --- | --- |
| 1 | D-13 reads as if originals were also on the internal disk | Accepted | Originals on the drive only; the runner's folder holds packed units and no seed, key, host map or original (D-13) |
| 2 | The proposal's archive note names two of row 31's requirements, D-8 four | Accepted | Proposal names the same four, scoped by kit (proposal, Capabilities) |
| 3 | Four files with one refused leave three units, which have no half | Accepted | Five files, one refused, four packed, two planted (spec, practice set) |
| 4 | The round-size fixture leaves 50 units free to reach 80 | Accepted | Fewer than 80 at 50 and at 100 (spec) |
| 5 | Packed size and calibration minutes in the proposal are unmarked | Accepted | Marked with their arithmetic and D-13 (proposal) |
| 6 | 10.6 MB per host has no basis shown | Accepted | 16,384 × 162 × 4 bytes, marked as arithmetic (Context, D-12) |
| 7 | Solar's 3 GiB is attributed to Answer 4 | Accepted | Cited to row 31 D-5; Answer 4 for the 1 GiB (D-9) |
| 8 | "Four fifths of the bursts" and "a fifth of the bytes" have no basis; 3.2 MB/s sits in a row measuring 0.17 MB/s | Accepted | Both fractions were wrong against the sheet: now 4,536 against 535 bursts and 11.2 against 33.9 MB median (sheet sections 6, 7); 3.2 MB/s cited to section 2 (Context) |
| 9 | The 25 ms period cap and the 0.5% S/N loss have no basis | Accepted | 25 ms marked as this proposal's choice with its reason; 1 − 1 ÷ √1.01 shown (D-3, D-4) |
| 10 | The channel grid and 0.98304 ms are unmarked | Accepted | Marked as measured on the one file read, with `pack.py` checking every file (D-2) |
