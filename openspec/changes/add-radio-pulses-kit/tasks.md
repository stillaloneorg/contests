TDD: the executor writes each test first and records the red run; the green suite ends each phase. Each scenario in `specs/radio-pulses-kit/spec.md` has one test with its exact title, all in `tests/test_radio_kit.py` (8 tests). Each test is checked once by the mutation named beside it: apply it, see the test fail, revert, and write the result in the pull request. Synthetic units, fixture files and dummy keys only; never a real hidden set. The build starts after row 31's build is merged (its scorer, sealed run and runbook exist) and after Fred's rights check. Run `python -m unittest` at the end of each phase.

Writer: the executor the integrator names at build time. The Claude session reviews the diff, runs the checks and commits. Every commit carries `Signed-off-by:`.

## 1. Proposal

- [x] 1.1 Read row 31's approved change, row 32's approved design, the M072 fact sheet, verification and fix run with artefacts, the planning folders and the board decisions; recorded in `design.md` → Context
- [x] 1.2 Measure one Catalog 2 file and a throwaway prototype (packing, one train, a train search); figures in Context, nothing committed
- [x] 1.3 Write `proposal.md`, `design.md` (D-1 to D-14, Open Questions 1 to 4) and the `radio-pulses-kit` spec
- [x] 1.4 `openspec validate add-radio-pulses-kit --strict` green
- [ ] 1.5 One review round each by Astra and Grok; matrix in `design.md` → Cross-review
- [ ] 1.6 Pull request `feat/add-radio-pulses-kit--proposal` → `feat/add-radio-pulses-kit`

## 2. Gate: Fred

- [ ] 2.1 Fred approves the proposal and answers Open Questions 1 to 4; answers recorded in `design.md`
- [ ] 2.2 Fred's rights check: CHIME/FRB Catalog 2 under CC BY 4.0 with its citation, and the fact sheet's `unit.py` for the incumbent under Apache 2.0. Nothing is adapted before his answer
- [ ] 2.3 Proposal merged into `feat/add-radio-pulses-kit`; row 31's build merged

## 3. Kit

- **Files:** `kits/radio-m072/*`, `requirements-host.lock`, `tests/test_radio_kit.py`, `tests/fixture/radio/`.

- [ ] 3.1 Write these tests first and record the red run:
- [ ] 3.1.1 The radio kit declares every field the scorer and the site read. Mutation: delete `round_units` from `kit.json`
- [ ] 3.1.2 Packing writes only the normalised array and hides the source. Mutation: copy the source's `tns_name` attribute into the `.npy` header's padding
- [ ] 3.1.3 Injected trains follow the published distribution. Mutation: draw the period from 2 ms instead of max(4 ms, 2 × width)
- [ ] 3.1.4 The practice loader rebuilds identical units and plants them reproducibly. Mutation: skip the digest check
- [ ] 3.1.5 The incumbent finds a bright train and stays quiet on noise. Mutation: raise the peak threshold from 4 to 40 σ
- [ ] 3.2 Implement D-2 to D-4, D-6 and D-7 (`source.py`, `pack.py`, `plants.py`, `inject.py`, `practice.py`, `incumbent/detect.py`, `RULES.md`, `kit.json` with provisional limits, `MANIFEST`); write `practice.jsonl` by the published rule from the CANFAR listing, recording each skipped burst and why; record the green run and `kit.sha256`
- [ ] 3.3 Fetch and pack the 50 default practice units twice into fresh folders; record time, bytes and that the digests match
- [ ] 3.4 Run the incumbent outside the sandbox on the 50 practice units with trains at the public seed; record its recall per bin and candidates per unit. If its overall recall is under 30%, stop and ask the integrator before calibrating

## 4. Scorer reads the kit

- **Files:** `scorer/formats.py`, `scorer/validate.py`, `scorer/score.py`, `scorer/prepare.py`, `tests/test_radio_kit.py`.

- [ ] 4.1 Write these tests first and record the red run:
- [ ] 4.1.1 Train candidates are validated and matched by the published rule. Mutation: change the match tolerance comparison from `<=` to `<`
- [ ] 4.1.2 The radio draw keeps practice bursts out and private material on the drive. Mutation: drop the practice exclusion from the pool
- [ ] 4.2 Implement D-5 and D-8: the format table, the cost rule and the kit source interface; record the green run and that row 31's whole suite stays green unchanged

## 5. Round size, review and runbook

- **Files:** `kits/radio-m072/roundsize.py`, `kits/radio-m072/incumbent/review.json`, `docs/scorer-runbook.md`, `tests/test_radio_kit.py`.

- [ ] 5.1 Write the test first and record the red run:
- [ ] 5.1.1 The round size is the smallest grid size that reaches the power. Mutation: require 81 of 100 instead of 80
- [ ] 5.2 Implement D-10; record the green run
- [ ] 5.3 The incumbent's review on the operator's Mac, codes only, in `incumbent/review.json` (row 31 D-3), before any sandboxed run
- [ ] 5.4 On the build VM, in the sealed run: the incumbent on the 200 practice units plant-free and with 4 trains each (1,000 runs); `roundsize.py`; record `round_units`, `round_power` and the time taken
- [ ] 5.5 Runbook: the radio draw (source, pause between files, refusals), the calibration of D-9 and the round-size figures; `LICENSE-CONTENT.md` attribution; `README.md`, `CLAUDE.md`, `AGENTS.md` (identical) and `docs/decisions.md`
- [ ] 5.6 `python -m unittest`, `openspec validate add-radio-pulses-kit --strict`, `cmp CLAUDE.md AGENTS.md`, `git diff --check` green, with times [measured]; a search of the tree finds no `.h5`, `.npy`, key, seed or host map

## 6. Calibration on the scoring machine (Fred, after the build is merged)

- [ ] 6.1 Fetch the practice set on the scoring machine; run the incumbent on the 200 units in the sealed run; record per-unit wall, CPU, peak memory, peak tasks, result and log bytes. If the longest unit exceeds 20 s, stop and ask Fred (D-9)
- [ ] 6.2 Freeze the limits by row 31's rule as answered in Open Question 4, write `round_units`, `round_power` and `round_hours` (from 6.1's mean seconds per unit) into `kit.json` by a pull request, regenerate `MANIFEST` and record the new `kit.sha256`. Row 32 opens no round on this kit before this merge
