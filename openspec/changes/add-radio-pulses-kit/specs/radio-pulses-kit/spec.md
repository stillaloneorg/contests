## ADDED Requirements

### Requirement: Radio kit contents and fingerprint
The kit `radio-m072` SHALL be a row 31 kit under `kits/radio-m072/`, fingerprinted by `kit.sha256` over its `MANIFEST`. Its `kit.json` SHALL name the source (CHIME/FRB Catalog 2, release `20251231`, DOI 10.11570/25.0066, CC BY 4.0), the unit format, the candidate format `train`, the cost rule, the match rule, the plant distribution, the rule that at least as many units are plant-free as planted and at most one train is planted per unit, the bins, the bootstrap, `round_units`, the practice settings, the limits and row 32's public fields. No hidden unit, key, seed, host map, planted share or source data file SHALL be part of the kit.

#### Scenario: The radio kit declares every field the scorer and the site read
- **GIVEN** the committed `kits/radio-m072/`
- **WHEN** the fingerprint command and the kit-field check run on it
- **THEN** the fingerprint is 64 lowercase hex characters and every required `kit.json` field is present with its type
- **AND** the check fails when any one required field is removed, and the tree holds no `.h5`, `.npy` or key file

### Requirement: Packed unit format
A packed unit SHALL be one file `data.npy` holding a float32 array of 1,024 channels × 162 samples in descending frequency, each channel normalised by its median and 1.4826 × its median absolute deviation, with channels outside the source's good-channel mask set to NaN. The packer SHALL read only the source's data, good-channel mask, frequency and time index; SHALL refuse a source file of another shape or sample time; and SHALL write no name, time, dispersion measure, fitted model or attribute. Planted and plant-free units SHALL pass through the same code path and differ only in the planted values.

#### Scenario: Packing writes only the normalised array and hides the source
- **GIVEN** a synthetic HDF5 file in the Catalog 2 layout whose attributes carry a burst name, a DM, an arrival time, a contact name and a fitted model
- **WHEN** it is packed once plain and once with a train planted
- **THEN** each unit folder holds only `data.npy` with dtype float32, shape (1024, 162) and good channels of median 0, and none of those strings occurs in its bytes
- **AND** both files have the same size and header, they differ only where the train was added, and a file of shape 16384 × 161 is refused

### Requirement: Published plant distribution
The injector SHALL draw from a seeded generator, per planted unit, one train of 4 to 8 identical Gaussian pulses with width (FWHM) 1 to 4 ms, period from max(4 ms, 2 × width) to min(25 ms, 100 ms ÷ (pulses − 1)), residual dispersion measure 0 to 1.5 pc cm⁻³ and per-pulse signal-to-noise 5 to 20 on a logarithmic scale, placed so every pulse at every channel lies at least 5 ms inside the window. The per-pulse signal-to-noise SHALL equal the root of the sum of one pulse's squared added values. The same seed and unit SHALL give the same bytes and the same truth.

#### Scenario: Injected trains follow the published distribution
- **WHEN** the injector plants 1,000 trains into a synthetic unit at a fixed seed
- **THEN** every drawn parameter lies within its published range, every period is at least max(4 ms, 2 × width), every pulse lies at least 5 ms inside the window at the top and bottom channels, and each pulse's recomputed signal-to-noise equals the drawn value within one part in a million
- **AND** a second run at the same seed gives identical bytes and truth

### Requirement: Train candidates and their match
For a kit whose candidate format is `train`, a valid result SHALL be row 31's object with exactly `day` and `candidates`, each candidate an object with exactly `t_ms` and `score`, where `t_ms` is a list of 4 to 64 finite numbers, strictly increasing, each at least 0 and below 159.25, and `score` is finite; any other check of row 31's validation SHALL apply. A plant SHALL be recovered when one candidate has at least 4 of the plant's pulses each within 1.5 ms, inclusive, of some time in its `t_ms`. Each plant SHALL count once and every candidate SHALL count against the score. With the cost rule `per_candidate`, the score SHALL be plants recovered − λ × candidates.

#### Scenario: Train candidates are validated and matched by the published rule
- **GIVEN** a key with one planted unit whose train has 5 pulses and one plant-free unit
- **WHEN** results are scored that give one candidate with 4 times within 1.5 ms of 4 pulses, one with only 3 such times, one with a time 1.6 ms off, two candidates that each match the train, and an empty list on the plant-free unit
- **THEN** the first and the pair each recover the plant once, the others do not, every candidate counts in the candidate total, and the plant-free unit adds nothing to either
- **AND** a candidate with 3 times, decreasing times, a time of 159.25, a `NaN` or an extra field makes the result `invalid` with a reason code and no score

### Requirement: Practice set
The practice set SHALL be 200 public Catalog 2 bursts chosen by the published rule and listed with URL, bytes and SHA-256; the loader SHALL fetch the first K of them, refuse a file whose digest differs, pack each as a unit and, given a seed, plant half of them by the injector and write their truth beside them. Practice bursts SHALL never enter a hidden set, and no practice data SHALL be committed.

#### Scenario: The practice loader rebuilds identical units and plants them reproducibly
- **GIVEN** a local fixture server holding three synthetic source files listed in a fixture practice list, one with a wrong digest
- **WHEN** the loader fetches the list twice into fresh folders, the second time with a seed
- **THEN** it refuses the file with the wrong digest and names it, the other units have identical bytes in both runs apart from the planted values, and the seeded run writes truth for its planted units
- **AND** the same seed gives the same truth and bytes on a third run

### Requirement: Measured round size
The round size SHALL be measured on the practice set with row 31's bootstrap: per-unit recoveries and candidates of the incumbent on each practice unit plant-free and with four seeded trains; for each of 50, 100, 150 and 200 units, 100 seeded trial sets, half planted, compared against a champion that keeps each of the incumbent's recoveries with probability 0.8. `round_units` SHALL be the smallest size at which the conclusion is `replaces` in at least 80 of 100 trial sets, or 200 with the power reached; `kit.json` SHALL record the size, the power and the machine hours.

#### Scenario: The round size is the smallest grid size that reaches the power
- **GIVEN** synthetic per-unit results in which a 20% loss of recoveries is told apart at 150 units but not at 100
- **WHEN** the round-size measurement runs twice at the kit's seed
- **THEN** both runs report 150 with the same power
- **AND** with results that never reach 80 of 100, it reports 200 and the power reached

### Requirement: Hidden draw for the radio kit
The hidden draw SHALL run only after row 31's freeze, on the scoring machine, from the eligible Catalog 2 bursts less the practice bursts. It SHALL leave at least as many units plant-free as planted, with the planted share a private argument recorded only in the key, plant at most one train per planted unit, and pack every unit by the same path. Seed, key, host map, originals and planted share SHALL be written only to the private store, and only the packed units to the runner's folder.

#### Scenario: The radio draw keeps practice bursts out and private material on the drive
- **GIVEN** a freeze record, a fixture pool of dummy source files that includes two practice bursts, and a planted share of 0.4
- **WHEN** the draw makes 10 units
- **THEN** no practice burst is among the hosts, at most 4 units carry a train and none carries two, and the key, seed and host map exist only in the private store
- **AND** the runner's folder holds only `uNN/data.npy` files, all with the same modification time and size

### Requirement: Reviewed incumbent
The kit's incumbent SHALL be a single-file, single-threaded, deterministic program using NumPy and the standard library that searches residual dispersion measures 0 to 1.5 pc cm⁻³ in steps of 0.05 and boxcars of 1 to 4 samples for at least 4 peaks above 4 robust σ with 3 spacings equal to within one sample, and reports at most one candidate per unit in the `train` format. It SHALL carry an approved review record bound to its digest before any calibration.

#### Scenario: The incumbent finds a bright train and stays quiet on noise
- **GIVEN** two synthetic units of Gaussian noise, one with a planted train of per-pulse signal-to-noise 15 and one plant-free
- **WHEN** the incumbent runs on each twice
- **THEN** it reports one candidate on the planted unit that recovers the train by the match rule, and an empty list on the plant-free unit
- **AND** both runs give identical bytes
