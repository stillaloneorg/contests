## Context

Row 31 designs one sealed scorer and one private kit (solar M061); row 32 opens public contests and names this kit as the first (311.1a). This change adds the second kit to row 31's contract. `contests` holds row 31's approved proposal at `feat/add-contest-scorer` 31c11fe, with no code. The facts below were read or measured on 2026-12-04.

| Fact | Where | Consequence here |
| --- | --- | --- |
| The planning material defines the radio idea in one fact sheet and one fix run: CHIME/FRB Catalog 1 and 2, with Breakthrough Listen as an option; GO as a detector contest (145a). Searched `08-brainstorm/` and `12-plan/` for "radio", "pulse", "FRB", "CHIME", "Breakthrough Listen" and "filterbank": the hits point to the sheet (`contest-engine.md` item 2: "synthetic plants already pass, the data is small (37 GB pilot), entries are cheap"; decisions 126, 143, 145 in `decisions-2026-11-28.md`; rows 32 and 34 in `plan-draft.md`); "filterbank" occurs nowhere. | `05-fact-sheets/batch3-radio/sheets/M072.md`, `fixes/M072-fix-report.md` | The data source is settled by the sheet, not an open question. |
| Catalog 2: release `20251231`, DOI 10.11570/25.0066, 4,539 events, 4,536 with a dynamic spectrum; each `<TNS>_stokesi_dynamic_spectrum.h5` holds `data` 16,384 × 162 float32 (dedispersed), `good_freq`, `index_map/freqs`, `index_map/times`, a fitted `model`, absolute `times`, and attributes including `burst_parameters_json` with the DM and arrival time. Files: 53.76 GB, median 11.2 MB, p90 14.3 MB, max 147.4 MB. | Sheet sections 2, 7, artefacts `counts.txt`, `header_FRB20210427C_c2.txt` [measured 2026-11-29] | Catalog 2 is the source: four fifths of the bursts, a 159 ms window that holds a train (Catalog 1's `wfall` is 19 samples), and a fifth of the bytes per burst. Only `data`, `good_freq` and the two index maps are read. |
| On 2026-12-04 the same file, `FRB20210427C`, answered anonymously after three redirects with 10,112,081 bytes and SHA-256 `276b2e92…089c6c`, equal to the sheet's; the transfer took 59 s (0.17 MB/s). The DOI resolves to CADC's landing page. | `curl` [measured] | The address is stable over five days; download rates of 0.17 to 3.2 MB/s are planned for. |
| Licence: "Data deposited into the CADC archive are public domain and made available under the Creative Commons License CC BY 4.0"; the CHIME page asks users to cite the catalogue paper. CADC also says its collections "are not intended for general public use". The HDF5 attributes and listings carry uploader and contact names. | Sheet section 3, 16 [read 2026-11-29] | Fred's rights check (task 2.2); attribution in `RULES.md` and `LICENSE-CONTENT.md`; the packer copies no attribute. CADC courtesy: Open Question 3. |
| The fix run found that, with the public originals, a 2-D cross-correlation identifies the host of every sanitised unit (40 of 40); from catalogue features alone the true host ranked 228th of 536 (median). | Fix report section 3 [measured] | The sealed run (no network, 256 KiB entry) keeps originals out of reach; units need no noise re-draw (D-11). |
| `unit.py` (about 150 lines, NumPy and h5py) recovered 4-pulse trains in 3 of 3 hosts at 0.15 σ per channel per sample, and at 0.3 of that amplitude in 1 of 1; CPU 0.24 to 3.5 s per unit at full resolution. The first comb test raised a false alarm on a real burst. | Sheet sections 8, 9, artefacts `unit_results_summary.txt` [measured] | The incumbent adapts its T1 path (D-6). Combs and sweeps are left out (Open Question 1). |
| Catalog 2 has 340 events with more than one sub-burst and 35 with 4 or more (max 9). | Artefacts `counts.txt` [measured] | Natural multi-component bursts are the main false-alarm class; they stay in the units and cost a candidate that flags them. |
| A prototype on `FRB20210427C` (Python 3.9, NumPy 2.0.2, Apple M1): packing to 1,024 channels 0.09 CPU-s; packed unit 663,680 bytes; 725 of 1,024 channels good; a train search with 31 dedispersion trials and 4 widths 0.03 to 0.05 CPU-s per unit, missing a 5-pulse train at per-pulse S/N 5 and finding it at 8 and 12 with the right times and residual DM 0.75 against 0.8; Python start with NumPy and the load 0.21 to 0.30 s; peak memory 117 MB including h5py. | Throwaway script, not committed [measured 2026-12-04] | Figures for the unit format, the S/N range and the time estimates (D-13). Not a test of the kit. |
| Row 32 requires from each public kit `summary`, `match_rule_text`, `bin_labels`, `limit_labels`, `round_units`, the practice loader and the injection tool; practice sets are built on the scoring machine with plants from the kit's injection tool at the round's public `practice_seed`; the kit names the public real-data source for real-data batches. Row 32 plans for up to 20 machine-hours a week. | Site `origin/feat/add-contest-rounds`, design D-2, D-5, Risks | D-2, D-7, D-9. |
| Row 31 D-6 and D-7 fix one candidate format (`frames`, `xy`, 512-pixel bounds) and score R − λ × C ÷ U; D-4 draws SOHO frames inside `prepare.py`; Answer 3 freezes limits at twice the incumbent's measured maxima, with wall time kept at its published value. | `contests` `feat/add-contest-scorer`, design | D-8 moves the candidate format, cost rule and source into the kit; Open Questions 2 and 4. |
| The scoring machine is a 2012 MacBook Pro with 8 GB of RAM running Omarchy (Ivy Bridge, x86-64-v2); not yet measured (row 31 task 2.4, P240). | Row 31 D-14; board P84, P240 | Every machine figure here is estimated and marked. |

Planning sources read: the fact sheet, its verification and fix report with their artefacts; `08-brainstorm/contest-engine.md`, `decisions-2026-11-28.md` (126, 143, 145, 149); `12-plan/plan-draft.md`, the row 31 and row 32 prompts; row 31's approved change; row 32's approved design; board decisions P84, P85, P155, P203, P205, P207, P240 to P242, P250.

## Goals / Non-Goals

Goals: a public kit an entrant can practise on in an afternoon; a hidden set made only on the scoring machine after the freeze, from data no entry can reach; a match rule and plant distribution a reader can check; a round size measured, not guessed; nothing private in any repository.

Non-goals: changes to the sealed run, the review gate, `result.v1`, replay or the bootstrap (row 31); rounds, practice scheduling, standings and publication (row 32); a mirror of CHIME data; the checking stage's hidden items (the fix run's synthetic recipe belongs there).

Left out to keep the change small: Catalog 1 (535 bursts, 19-sample window), the baseband release (370 GB) and the 21 Breakthrough Listen files (licence open); frequency combs and non-ν⁻² sweeps as plants (Open Question 1); more than one train per unit; any rule keeping plants away from the natural burst (overlap is rare and costs every entrant alike); a record of which hosts earlier rounds used (plants are fresh each round and hosts are never published); a per-kit trusted image.

## Decisions

### D-1. Layout

```
kits/radio-m072/   RULES.md kit.json source.py pack.py plants.py inject.py practice.py practice.jsonl
                   roundsize.py requirements-host.lock incumbent/detect.py incumbent/review.json MANIFEST
scorer/            formats.py (new); validate.py score.py prepare.py (read the kit, D-8)
tests/             test_radio_kit.py fixture/radio/
```

Row 31's stack: Python 3.12, `python -m unittest`. Entries and the incumbent use only NumPy, SciPy and the standard library from row 31's trusted image; `data.npy` loads with `numpy.load(..., allow_pickle=False)`, so the image gains no package. Reading HDF5 needs h5py on the host only: `requirements-host.lock` pins it with hashes for the host virtual environment of `source.py`, `pack.py` and `practice.py`. `roundsize.py`, like the scorer, uses the standard library only.

### D-2. The kit and `kit.json`

`MANIFEST` and `kit.sha256` exactly as row 31 D-2. `kit.json` adds, beside row 31's fields:

- `source`: `{"name": "CHIME/FRB Catalog 2", "release": "20251231", "doi": "10.11570/25.0066", "licence": "CC BY 4.0", "url_pattern": ".../25.0066/data/dynamic_spectra/data/<TNS>_stokesi_dynamic_spectrum.h5"}`; row 32 uses it as the real-data source.
- `unit_format`: one file `data.npy`, float32, shape [1024, 162], C order; channel c centred at 800.0 − 0.390625 × c MHz; sample i covers [i × 0.98304, (i + 1) × 0.98304) ms; masked channels NaN.
- `candidate_format`: `"train"`; `cost`: `"per_candidate"`, λ = 0.5 (Open Question 2); `overlay`: null; `match`: 4 pulses within 1.5 ms.
- `plants`: the distribution of D-4, verbatim; `planted_rule`: "at least as many plant-free units as planted; at most one train per unit" (Open Question 1).
- `bins` (D-5); `bootstrap`: row 31's method, B = 10,000, seed 72; `round_units`, `round_power` and `round_hours` (D-10); `practice`: list file, 50 units for practice scoring, planted share 0.5; `limits` (D-9).
- Row 32's public fields: `summary` "Find artificial pulse trains in real CHIME/FRB radio data."; `match_rule_text` "A train counts as found when one candidate gives at least 4 of its pulse times within 1.5 ms."; `bin_labels`; `limit_labels`. These words are dry kit text, shown to Fred in the pull request.

### D-3. Unit format and packing (`source.py`, `pack.py`)

`source.py` lists eligible bursts (Catalog 2 events with a dynamic spectrum, from the CANFAR listing), fetches one file with a pause between files, and returns URL, bytes and SHA-256. `pack.py ORIGINAL OUTDIR` reads `data`, `good_freq`, `index_map/freqs` and `index_map/times` only; puts frequency in descending order; refuses a file whose shape is not 16,384 × 162 or whose sample time differs from 0.98304 ms by more than 0.1% (such bursts leave the pool); sets channels outside `good_freq` to NaN; averages each 16 adjacent channels ignoring NaN (a coarse channel with no good fine channel is NaN; averaging 16 also removes the 16-channel upchannelisation ripple [sheet section 8]); normalises each coarse channel by its median and 1.4826 × its median absolute deviation over the 162 samples (a zero deviation gives NaN); writes `data.npy` as float32. No name, time, DM, model, mask list or attribute is written; the masked rows are the host's own. Packing runs in float64 and casts once, and plants (D-4) are added before the cast, so a planted and a plant-free unit differ only in the planted values.

### D-4. What is planted (`plants.py`, `inject.py`)

At most one train per planted unit, drawn from a NumPy `Generator(PCG64(seed))`:

| Parameter | Draw | Basis |
| --- | --- | --- |
| Pulses n | integer, uniform 4 to 8 | T1 needs 4 [sheet section 1]; 8 keeps the train inside the window |
| Width (FWHM) | uniform 1 to 4 ms; Gaussian profile | 1 to 4 samples, the incumbent's boxcars |
| Period P | uniform from max(4 ms, 2 × FWHM) to min(25 ms, 100 ms ÷ (n − 1)) | Pulses never overlap; P > 3 ms keeps the 1.5 ms match unambiguous; the train spans at most 100 ms |
| Residual DM δ | uniform 0 to 1.5 pc cm⁻³; delay 4.148808 ms × δ × ((ν/GHz)⁻² − 0.8⁻²) | Up to 29.1 ms across the band [arithmetic]; units are already dedispersed at the burst's DM, so an artificial train at another DM shows a residual sweep |
| S/N per pulse | log-uniform 5 to 20 | The prototype missed 5 and found 8 [measured, one host]; 20 is plainly visible |
| First pulse t₁ | uniform from 5 ms to 159.25 − 5 − (n − 1) × P − delay(δ, 400.39 MHz) ms | Every pulse at every channel lies at least 5 ms (about 3 profile σ) inside the window |

The pulse k arrives at the top channel (800.0 MHz) at t₁ + k × P and at channel c δ-delayed. The added value at channel c and sample i is A × exp(−½((tᵢ − t_k,c)/s)²), tᵢ the sample centre, s = FWHM ÷ 2.3548, on good channels only. A is set so that the root of the sum of one pulse's squared added values equals its S/N: the matched-filter S/N in unit-σ noise. `inject.py UNITDIR SEED` plants one train into a packed unit and prints its truth; the same seed and unit give the same bytes. The key holds, per planted unit, `{t_ms: [top-channel arrival times], n, fwhm_ms, period_ms, dm, snr}`.

### D-5. Candidates, match and bins (`scorer/formats.py`)

- **Candidate** (`train`): an object with exactly `t_ms` and `score`; `t_ms` a list of 4 to 64 finite numbers, strictly increasing, each 0 ≤ t < 159.25 (162 × 0.98304); `score` finite. The result object keeps row 31's `{"day", "candidates"}`; `day` holds the unit name. Every other check of row 31 D-6 applies (bytes, UTF-8, duplicate keys, non-finite numbers, unknown fields, reason codes and schema paths).
- **Match.** A plant is recovered when one candidate has at least 4 of the plant's pulses each within 1.5 ms (inclusive) of some time in `t_ms`. Each plant counts once; every candidate counts against the score, matched or not. Since P > 3 ms, a time is within 1.5 ms of at most one pulse.
- **Bins** (`recovered/of`): S/N per pulse [5, 8), [8, 12), [12, 20]; pulses 4–5, 6–8; residual DM [0, 0.5), [0.5, 1.5]; width [1, 2), [2, 4] ms.

### D-6. Incumbent (`incumbent/detect.py`)

The T1 path of the fact sheet's `unit.py`, adapted after Fred's rights check: zero the NaN channels; for δ from 0 to 1.5 in steps of 0.05, shift each channel by its rounded delay to the top channel and sum; for boxcars of 1 to 4 samples, take local peaks above 4 robust σ; keep runs of at least 4 consecutive peaks whose 3 spacings differ by at most one sample; output the run with the highest summed peak σ as one candidate (times = peak sample centres), or an empty list. Deterministic, single-threaded, NumPy only, no note field. Reviewed on the operator's Mac like any entry (row 31 D-3) before calibration.

### D-7. Practice set (`practice.jsonl`, `practice.py`)

200 Catalog 2 bursts chosen by a fixed public rule: the eligible events sorted by (`mjd_400`, `tns_name`), index ⌊(i + 0.5) × N ÷ 200⌋ for i = 0 to 199, skipping any that `pack.py` refuses and taking the next. Each line: unit name `pNNN`, URL, bytes, SHA-256. `practice.py [--count K] [--seed S] OUTDIR` fetches the first K (default 50), checks each digest, packs, and with `--seed` plants the first K at planted share 0.5 by `inject.py`, writing the truth beside the units (practice truth is public). No data is committed. These 200 bursts never enter a hidden set. Practice units contain natural bursts; a candidate on one costs as anywhere else.

### D-8. What the scorer reads from the kit

Row 31's scorer is not built; its build, or this change's if it comes later, takes three things from `kit.json` instead of fixing them:

- `candidate_format` → `scorer/formats.py`: `track` (row 31 D-6 and D-7, solar) or `train` (D-5). Each format supplies its candidate check, its match and its bins.
- `cost` → `per_unit_mean` (R − λ × C ÷ U, solar) or `per_candidate` (R − λ × C). The bootstrap uses the same expression per resample.
- The source → `prepare.py draw` calls the kit's `source.py` (list, fetch) and `pack.py`, and its `plants.py`; `overlay` null skips the overlay.

Everything else in `prepare.py`, `run.py`, `result.v1` and replay is unchanged.

### D-9. Limits and fit to the scoring machine

Provisional limits in `kit.json`, frozen by row 31's calibration on the scoring machine:

| Limit | Provisional | Basis |
| --- | --- | --- |
| `cpus` | 1.0 | Row 31 rule |
| `wall_seconds` | 30 per unit | The incumbent should take 1 to 1.5 s there [estimated: 0.3 s on an M1 × 3 to 5]; 30 s leaves 20 times that for heavier searches and caps a 150-unit program at 75 minutes [this proposal's choice] |
| `memory` | 1 GiB | Prototype peak 117 MB with h5py [measured]; 1 GiB is an eighth of the machine, against solar's 3 GiB (Open Question 4) |
| `tasks` | 32 | Row 31 |
| `scratch_bytes`, `result_bytes`, `log_bytes`, `entry_bytes` | 64 MiB, 1 MiB, 1 MiB, 256 KiB | Row 31 |

Calibration: the incumbent on the 200 practice units in the sealed run on the scoring machine; record per-unit wall, CPU, peak memory, peak tasks, result and log bytes. If the incumbent's longest unit exceeds 20 s (two thirds of 30 s), stop and ask Fred, as row 31 D-14 does for 300 s.

### D-10. Round size (311.2a; `roundsize.py`)

1. Run the incumbent on each of the 200 practice units plant-free and with 4 trains drawn at the public seed 72 (1,000 runs); record per unit and variant r (0 or 1) and c.
2. For U in 50, 100, 150, 200, make 100 trial sets: U distinct practice units, half planted, each planted unit taking one of its 4 variants, all by `random.Random(72)`.
3. In each trial set, the champion is the incumbent with each of its recoveries dropped with probability 0.2 (same generator): it recovers 80% as much, with the same candidates. Run row 31 D-8's bootstrap (B = 10,000, the kit's seed), challenger = incumbent.
4. `round_units` is the smallest U at which the conclusion is `replaces` in at least 80 of 100 trial sets; if none, 200 and the power reached. `kit.json` records `round_units`, `round_power` and `round_hours` (D-13), by the pull request that freezes the limits.

Steps 1 and 2 need no scoring machine: r and c do not depend on the machine unless the code-path check of row 31 D-14 finds a difference. Estimate before measurement: about 120 units if the incumbent recovers 60% of plants, so 150 on the grid [estimated: normal approximation, difference 0.12 per planted unit]. The power holds for half planted; a round with fewer planted units, which the operator may choose privately, has less.

### D-11. Hidden draw (scoring machine only)

Row 31 D-4 with this kit's source: after `freeze.json`, a fresh 128-bit seed; `round_units` bursts drawn from the eligible pool less the 200 practice bursts (4,336 of 4,536 [measured counts; shape uniformity not verified]), fetched one at a time with a pause; each packed; the planted share chosen privately, at most half; one train per planted unit; every unit written in one shuffled pass, named `uNN`, with one constant file time. Private and only on the removable drive: seed, key, the map from `uNN` to burst name and URL (the host map), originals, planted share. Packed units also go to the runner's folder. Hosts may recur in later rounds with fresh plants; no host map is ever published. Row 34's restricted-material check adds "host map" to its list.

### D-12. Threat model additions

Row 31 D-11 holds. Specific to this kit:

| Attempt | Stopped by |
| --- | --- |
| Identify the host burst and subtract its public original (40 of 40 with originals, fix run) | No network; originals absent; 53.76 GB cannot fit in 256 KiB; catalogue features alone ranked the true host 228th of 536 [measured]; the review flags data blobs |
| Read the burst's name, DM, time or fitted model | `pack.py` writes only the normalised array (D-3); the packing test searches the unit's bytes for them |
| Tell planted from plant-free by format or file | One code path, float32, identical `.npy` header and size, constant file times; masks come from the host and planting does not change them |
| Tune to the set's make-up | The planted share is private; "at most one train per unit" is public (Open Question 1) |
| Learn hosts across rounds | Only aggregates are published (row 31 D-13); plants are fresh each round |

### D-13. Cost and the owner's time

Nothing is bought; nothing runs on Cloudflare. Per round of 150 units, all [estimated] unless marked:

- **Download:** about 1.8 GB of originals (53.76 GB ÷ 4,535 × 150 [measured total]); 10 minutes at 3.2 MB/s to 3 hours at 0.17 MB/s [measured rates].
- **Drive:** originals 1.8 GB, packed units 0.1 GB (663,680 bytes × 150 [measured unit]) on the drive and again on the internal disk; row 31's image archives come on top (about 0.4 GB per program, row 31 D-14). A 16 GB drive holds several rounds.
- **Machine:** per program 150 × 2 to 4.5 s = 5 to 11 minutes, replay as much again (container start 1 to 3 s, not measured anywhere; the entry 0.9 to 1.5 s); worst case 150 × 30 s = 75 minutes, 2.5 hours with replay. At row 32's 20 hours a week: about 55 to 120 typical programs with replay, or 8 worst-case ones. Practice scoring of one entry: 50 units, 2 to 4 minutes typical, 25 minutes at worst.
- **Once:** the practice set (about 2.4 GB, 13 minutes to 4 hours at the measured rates) on the scoring machine and on the build VM; the calibration's 200 timed runs on the scoring machine, 7 to 15 minutes; the round-size runs (1,000 incumbent runs) on the build VM, under an hour; `roundsize.py` minutes [estimated: 400 bootstraps in pure Python].
- **Fred's hands:** the rights check, about 20 minutes; the calibration session, about an hour; per round nothing beyond row 32's runbook.

### D-14. Contradictions between sources, and how each ends

- Row 31 fixes the candidate format, the cost and the source in the scorer; this kit needs others: they move into `kit.json` (D-8), solar unchanged.
- Row 31 Answer 3 freezes memory at twice the incumbent's peak; for this light incumbent that is about 0.25 GiB [estimated]: Open Question 4.
- Row 31 Answer 8 keeps solar's plants per unit private; here "at most one train" is published: Open Question 1.
- Row 31 says practice days carry no plants; row 32 D-5 adds practice plants at a public seed: `practice.py --seed` serves both.
- The fact sheet's signature has four tests (trains, combs, sweeps, repeated morphology); this kit plants trains with a residual sweep only: Open Question 1.
- 311.1a planned about 3.5 to 5 machine-hours to calibrate, from row 31's solar figures; this kit's estimate is the practice download plus 7 to 15 minutes of runs (D-13).
- The result keeps the field name `day` for a unit that is not a day, so row 31's contract is unchanged.

## Risks

- Real CHIME data has heavy tails and natural multi-component bursts (35 of 4,539 with 4 or more sub-bursts); a detector that flags them pays for it. Accepted: that is the false-alarm class the contest is about.
- A plant overlapping the natural burst may be unrecoverable; it costs every entrant alike.
- Shape uniformity of all Catalog 2 files is not verified (one file read); `pack.py` refuses others and the practice rule skips them.
- CADC may object to entrants fetching practice data; a mirror is Open Question 3(b).
- The round size holds for half planted (D-10); with fewer planted units, a real improvement may retain the champion more often.
- All machine figures are estimates until row 31's task 2.4 and this kit's calibration.
- The incumbent's recall on the published distribution is unknown until task 3.4; a weak incumbent raises the round size.

## Rollback

Close the proposal PR. After a build: remove `kits/radio-m072/` and the format entry; row 32 has no public kit until another is approved.

## Open Questions for Fred

Answer as "1a, 2a"; option a is the default and the build uses it unless you say otherwise.

1. **What is planted, and what is published about it?**
   - (a) Pulse trains only, at most one per unit; the rule "at most one train per unit" is public, the planted share private.
   - (b) Also frequency combs and non-ν⁻² sweeps (the fact sheet's T2 and T3): three plant kinds, three match rules and more bins; a comb was found only at 9 σ per tooth [measured, one host].
   - Default: a.
2. **What does a false candidate cost?**
   - (a) Half a recovery each: score = recovered − 0.5 × candidates. At most one train per unit and half the units plant-free make precision part of the task.
   - (b) Solar's rule: recovered − 0.5 × mean candidates per unit; at 150 units a false candidate costs 0.003 of a recovery, so guessing is nearly free.
   - Default: a.
3. **Where do entrants get practice data?**
   - (a) From CADC, through `practice.py`: 50 units, about 0.6 GB, 3 minutes to an hour [estimated at the measured rates]; $0.
   - (b) Also a copy of the 200 packed practice units (about 133 MB) hosted by Still Alone, with attribution: under $0.01 a month [estimated: object storage at about $0.015 per GB-month], one upload by you, and a hosting step outside this repository.
   - Default: a.
4. **How much memory may an entry use?**
   - (a) 1 GiB per unit, frozen as published unless the incumbent's peak plus the host's needs do not fit; it departs from Answer 3's "twice the incumbent's peak" for memory only.
   - (b) Answer 3 as written: about 0.25 GiB [estimated: twice a 117 MB peak].
   - Default: a.

## Answers

None yet.
