## ADDED Requirements

### Requirement: Radio kit contents and fingerprint
The kit `radio-m072` SHALL be a row 31 kit under `kits/radio-m072/`, fingerprinted by `kit.sha256` over its `MANIFEST`. Its `kit.json` SHALL name the source (CHIME/FRB Catalog 2, release `20251231`, DOI 10.11570/25.0066, CC BY 4.0), the unit format, the candidate format `train`, the cost rule `per_candidate` with λ = 0.5 (score R − 0.5 × C, with C every candidate of the round), the match rule, the plant distribution, the rule that at least as many units are plant-free as planted and at most one train is planted per unit, the bins, the bootstrap, `round_units`, the practice settings, the limits of 30 s of wall time and 1 GiB of memory per unit on one CPU, and row 32's public fields. Pulse trains SHALL be the only plant. No hidden unit, key, hidden-set seed, host map, planted share of a hidden set, list of planted units or source data file SHALL be part of the kit.

#### Scenario: The radio kit declares every field the scorer and the site read
- **GIVEN** the committed `kits/radio-m072/`
- **WHEN** the fingerprint command and the kit-field check run on it
- **THEN** the fingerprint is 64 lowercase hex characters, every required `kit.json` field is present with its type, the cost rule is `per_candidate` with λ 0.5, and the limits are 30 s, 1 GiB and one CPU
- **AND** the check fails when any one required field is removed, and the tree holds no `.h5`, `.npy` or key file

### Requirement: One packing and planting path
Every unit, practice or hidden, planted or not, SHALL be made by one operation from one source file: read only the data, good-channel mask, frequency and time index; refuse a file of another shape, sample time or channel grid, or with fewer than 256 good coarse channels; average to 1,024 channels in descending frequency with masked channels NaN; scale each channel by its median and 1.4826 × its median absolute deviation; add white Gaussian noise of σ 0.1 to every good sample from the unit's seed, planted or not; add the train when planting; normalise every channel again by its median and 1.4826 × its median absolute deviation; cast once to float32; and write one file `data.npy` with no name, time, dispersion measure, fitted model or attribute. The truth of a planted unit SHALL be written only to the file the caller names, never to an output stream.

#### Scenario: Packing writes only the normalised array and hides the source
- **GIVEN** a synthetic HDF5 file in the Catalog 2 layout whose attributes carry a burst name, a DM, an arrival time, a contact name and a fitted model
- **WHEN** it is packed once plain and once with a train planted
- **THEN** each unit folder holds only `data.npy` with dtype float32 and shape (1024, 162), none of those strings occurs in its bytes, standard output and standard error are empty, the truth is only in the named file, and in both units every good channel has median 0 and scaled median absolute deviation 1 within float32 rounding
- **AND** both files have the same size and header, packing the same file with the same seed twice gives identical bytes and with another seed different bytes, and files of shape 16384 × 161, of sample time 1.0 ms, with a shifted channel grid, or with 255 good coarse channels are each refused with their own reason code

### Requirement: Published plant distribution
The plant draw SHALL use a seeded generator and give, per planted unit, one train of 4 to 8 identical Gaussian pulses with width (FWHM) 1 to 4 ms, period from max(4 ms, 2 × width) to min(25 ms, 100 ms ÷ (pulses − 1)), residual dispersion measure 0 to 1.5 pc cm⁻³ and per-pulse signal-to-noise 5 to 20 on a logarithmic scale, placed so every pulse centre at every channel lies at least 5 ms inside the 159.25248 ms window. The amplitude SHALL be the published nominal one: signal-to-noise ÷ √(good channels × σ_t × √π ÷ 0.98304 ms), with σ_t = FWHM ÷ 2.3548. The same seed SHALL give the same truth.

#### Scenario: Injected trains follow the published distribution
- **WHEN** 1,000 trains are drawn at a fixed seed for a synthetic unit with 700 good channels
- **THEN** every drawn parameter lies within its published range, every period is at least max(4 ms, 2 × width), every pulse centre lies at least 5 ms inside the window at the top and bottom channels, and each recorded amplitude equals the nominal formula within one part in a million
- **AND** a second draw at the same seed gives identical truth

### Requirement: Train candidates and their match
For a kit whose candidate format is `train`, a valid result SHALL be row 31's object with exactly `day` and `candidates`, each candidate an object with exactly `t_ms` and `score`, where `t_ms` is a list of 4 to 8 finite numbers, strictly increasing, each at least 0 and below 159.25248, and `score` is finite; any other check of row 31's validation SHALL apply. A time SHALL hit a pulse when it lies within 1.5 ms, inclusive, of the pulse's top-channel arrival time. A plant SHALL be recovered when one candidate's times hit at least 4 different pulses of it and at most one of the candidate's times hits no pulse of it. Each plant SHALL count once and every candidate SHALL count against the score.

#### Scenario: Train candidates are validated and matched by the published rule
- **GIVEN** a key with one planted unit whose train has 5 pulses at a 10 ms period and one plant-free unit
- **WHEN** results are scored that give one candidate with 4 times hitting 4 pulses, one of them exactly 1.5 ms off; one with only 3 hits; one whose fourth time is 1.6 ms off; one with 8 times at a 5 ms period; one with 5 times of which 4 hit and 1 misses; one with 6 times of which 4 hit and 2 miss; two candidates that each match the train; and an empty list on the plant-free unit
- **THEN** the first, the one-miss candidate and the pair each recover the plant once, the others do not, every candidate counts in the candidate total, and the plant-free unit adds nothing to either
- **AND** a candidate with 3 or 9 times, decreasing times, a time of 159.25248, a `NaN` or an extra field makes the result `invalid` with a reason code and no score

### Requirement: Practice set
The practice set SHALL be 200 public Catalog 2 bursts chosen by the published rule, without repeats, and listed with URL, bytes and SHA-256. The loader SHALL fetch the first K originals from the source's own addresses in the list into a cache, refuse a file whose digest differs, pack each by the single packing path and, given a seed, plant a seeded half of them and write their truth beside them. Practice bursts SHALL never enter a hidden set, and no practice data SHALL be committed.

#### Scenario: The practice loader rebuilds identical units and plants them reproducibly
- **GIVEN** a local fixture server holding five synthetic source files listed in a fixture practice list, one with a wrong digest
- **WHEN** the loader runs twice into fresh folders with the same seed, and once without a seed
- **THEN** it refuses the file with the wrong digest and names it, the two seeded runs give identical bytes and truth for the four other units with exactly two of them planted, and the unseeded run gives no truth file
- **AND** a planted unit equals what the packing path gives for the same original and plant seed, and the selection rule applied to a fixture list of 1,000 events returns indices ⌊(i + 0.5) × 1000 ÷ 200⌋ with no repeat when one of them is refused

### Requirement: Measured round size
The round size SHALL be measured on the practice set with row 31's bootstrap: per-unit recoveries and candidates of the reviewed incumbent on each practice unit, plant-free and with one seeded train; for each of 50, 100, 150 and 200 units, 100 seeded trial sets, half planted, in which the challenger keeps each recovery with probability 0.95 and the champion with probability 0.76, independently. `round_units` SHALL be the smallest size at which the conclusion is `replaces` in at least 80 of 100 trial sets, or 200 with the power reached; `kit.json` SHALL record the size, the power and the machine hours.

#### Scenario: The round size is the smallest grid size that reaches the power
- **GIVEN** synthetic per-unit results for which the measurement, with keep probabilities 0.95 and 0.76 at the kit's seed, gives fewer than 80 `replaces` of 100 at 50 and at 100 units, exactly 80 at 150 and 90 at 200
- **WHEN** the round-size measurement runs twice
- **THEN** both runs report 150 with power 0.80
- **AND** with results that never reach 80 of 100, it reports 200 and the power reached

### Requirement: Hidden draw for the radio kit
The hidden draw SHALL run only after row 31's freeze, on the scoring machine, taking hosts without replacement in a seeded order from the eligible Catalog 2 bursts less the practice bursts, replacing a refused host by the next, and stopping with reason `pool_exhausted`, writing nothing, when too few remain. It SHALL leave at least as many units plant-free as planted, with the planted share a private argument recorded only in the key, and which units are planted SHALL stay private until the round is scored, plant at most one train per planted unit, choose the planted units as a seeded sample of the accepted hosts and name units by a separate seeded shuffle, and make every unit by the single packing path at a seed derived from the private draw seed. Seed, key, host map and originals SHALL be written only to the private store, and only the packed units to the runner's folder.

#### Scenario: The radio draw keeps practice bursts out and private material on the drive
- **GIVEN** a freeze record, a fixture pool of eleven dummy source files of which one is refused by the packer, plus three practice bursts, and a planted share of 0.4
- **WHEN** the draw makes 10 units, and again 11 units
- **THEN** the first draw's hosts are exactly the ten accepted non-practice files, exactly 4 units carry one train each, the key, seed, host map and originals exist only in the private store, and the runner's folder holds only `uNN/data.npy` files with one modification time and size
- **AND** a draw at another seed plants a different set of unit names, and the second draw stops with `pool_exhausted` and writes nothing

### Requirement: Reviewed incumbent
The kit's incumbent SHALL be a single-file, single-threaded, deterministic program using NumPy and the standard library that searches residual dispersion measures 0 to 1.5 pc cm⁻³ in steps of 0.05 and boxcars of 1 to 4 samples for 4 to 8 consecutive peaks above 4 robust σ with spacings equal to within one sample, and reports at most one candidate per unit in the `train` format. Its approved review record SHALL be bound to its digest before its first run, tests and calibration included, and renewed whenever its bytes change.

#### Scenario: The incumbent finds a bright train and stays quiet on noise
- **GIVEN** two synthetic units of Gaussian noise, one with a planted train of per-pulse signal-to-noise 15 and one plant-free
- **WHEN** the incumbent runs on each twice
- **THEN** it reports one candidate on the planted unit that recovers the train by the match rule, and an empty list on the plant-free unit
- **AND** both runs give identical bytes, and the launcher refuses the incumbent when its review record's digest differs from its bytes
