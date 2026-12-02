TDD: the executor writes the tests first and records the red run; the green suite ends each phase. Each scenario in `specs/contest-scoring/spec.md` has one test with its exact title (17 tests): kit in `tests/test_kit.py`; preparation in `tests/test_prepare.py`; validation, scoring and bootstrap in `tests/test_scoring.py`; the review gate, launcher refusals, the six sandbox probes, the flood test and the fixture replay with its re-score in `tests/test_sealed_run.py`. Use synthetic units and dummy truth only; never a pilot key or a real hidden set. Sandbox tests run against rootless Podman on a local Linux host with cgroup v2; where none exists they report "not run" and the phase is not green. Run `python -m unittest` once at the end of each phase.

Writer: the executor the integrator names at build time. The Claude session reviews the diff, runs the checks and commits. Every commit carries `Signed-off-by:`.

## 1. Proposal

- [x] 1.1 Read the row 31 prompt and its sources, decisions P1 to P79, and the pilot folders; recorded in `design.md` → Context
- [x] 1.2 Set up OpenSpec in `contests` (P78, 139a) as the first commit of `feat/add-contest-scorer--proposal`
- [x] 1.3 Write `proposal.md`, `design.md` (D-1 to D-13, Open Questions 3 to 7, Answers 1 and 2) and the `contest-scoring` spec
- [x] 1.4 `openspec validate add-contest-scorer --strict` green (2026-12-02)
- [x] 1.5 One cross-review round: Astra high (reviewer B) "reject", 19 findings: 16 accepted, 3 accepted in part, none rejected; Gemini Neon high not run (unavailable). Matrix in `design.md` → Cross-review; validation green again (2026-12-02)
- [x] 1.5.1 Second review (integrator's reviewer, "fix first", 12 findings): 11 fixes applied, finding 12 needed none; table in `design.md` → Second review; validation green (2026-12-02)
- [ ] 1.6 Pull request `feat/add-contest-scorer--proposal` → `feat/add-contest-scorer`

## 2. Gate: Fred

- [ ] 2.1 Fred approves the proposal and answers or accepts Open Questions 3 to 8; answers recorded in `design.md`
- [ ] 2.2 Fred checks the M061 files and their rights: lists which of `plants.py`, `inject.py`, `build.py` (packing), `score.py`, the incumbent's `detect.py`, the planet-check scripts and pilot 2's practice manifest may be released under Apache 2.0 or CC BY 4.0, and which stay private. Nothing is adapted before this list exists
- [ ] 2.3 Proposal merged into `feat/add-contest-scorer`

## 3. Kit

- **Files:** `kits/solar-m061/*`, `scorer/prepare.py` (`kit` command), `tests/test_kit.py`.

- [ ] 3.1 Verify the pilot 2 files before adapting them, by reading them and running them on synthetic units with dummy truth only (no pilot key is opened or copied); write one line each in the pull request: `plants.py` and `inject.py` against their docstrings; `score.py` matching; `build.py` packing; the planet-check recipe against `planet-check/final-output.txt`
- [ ] 3.2 Write the test first and record the red run
- [ ] 3.2.1 The kit fingerprint changes when a release file changes
- [ ] 3.3 Adapt the released files into `kits/solar-m061/`; `excluded_days` from both pilots' day lists (dates only); write `practice.jsonl`, `kit.json` (provisional limits, D-5), `RULES.md`, `MANIFEST`; adapt the incumbent (Open Question 7) to the exact output fields (Open Question 5) and remove its debug file; record the green run and `kit.sha256`
- [ ] 3.4 `practice.py` rebuilds the five practice days; record the time, bytes and that two rebuilds give identical digests

## 4. Trusted image and the sealed run

- **Files:** `sealed/Containerfile`, `sealed/requirements.lock`, `sealed/entry.py`, `sealed/run.py`, `tests/test_sealed_run.py`, `tests/probes/`.

- [ ] 4.1 Build host: a Podman machine VM on the operator's Mac (Linux, rootless Podman, cgroup v2), where the executor runs the sandbox tests and the calibration of 4.4; phase 4 goes green there, and Fred's runbook step 5 confirms the probes on the scoring machine, which no agent touches. If the VM does not exist, stop and ask the integrator (owner step); install nothing without Fred's word
- [ ] 4.2 Write the tests below first and record the red run
- [ ] 4.2.1 A refused entry and an entry changed after review never start
- [ ] 4.2.2 The launcher refuses to start when a limit is unavailable or private storage is mounted
- [ ] 4.2.3 An approved test entry cannot reach the network
- [ ] 4.2.4 The input mount and paths outside disposable scratch reject writes
- [ ] 4.2.5 The entry cannot read the dummy key or the original unit
- [ ] 4.2.6 The process ceiling stops excess children and teardown leaves none running
- [ ] 4.2.7 CPU stays within quota and an over-time entry is terminated
- [ ] 4.2.8 The memory ceiling terminates an over-limit entry without a score
- [ ] 4.2.9 Flooding the result or either log stream hits the byte cap before parsing
- [ ] 4.3 Implement D-3 and D-5; record the green run, the Podman and kernel versions, and whether `--log-driver=passthrough` and `memory.peak` work
- [ ] 4.4 Calibrate (Open Question 3), after the incumbent's review on the operator's Mac (task 7.1, moved before this step): run the incumbent on the five practice days in the sandbox; record per-day wall, CPU, peak memory, peak tasks, result and log bytes; freeze the limits in `kit.json` (D-5 headroom rule); regenerate `MANIFEST`; record the new `kit.sha256`

## 5. Validation, scoring and the champion rule

- **Files:** `scorer/validate.py`, `scorer/score.py`, `tests/test_scoring.py`, `tests/fixture/`.

- [ ] 5.1 Write the tests below first and record the red run
- [ ] 5.1.1 A linked file, invalid schema or truncated result yields no score
- [ ] 5.1.2 Empty output candidates score correctly on a plant-free unit
- [ ] 5.1.3 Duplicate plant matches earn one recovery and each incurs the candidate cost
- [ ] 5.1.4 A candidate on a known object is neither a recovery nor a charge
- [ ] 5.1.5 An inconclusive bootstrap retains the champion
- [ ] 5.2 Implement D-6 to D-8; record the green run

## 6. Preparation, record and replay

- **Files:** `scorer/prepare.py` (`freeze`, `draw`), `scorer/replay.py`, `scorer/result.v1.example.json`, `tests/test_prepare.py`, `tests/test_sealed_run.py` (replay), `tests/fixture/`.

- [ ] 6.1 Write the tests below first and record the red run
- [ ] 6.1.1 Hidden-set preparation requires frozen entry and kit digests (with dummy originals; no download in tests)
- [ ] 6.1.2 Replaying the frozen fixture reproduces its score and safe result fields
- [ ] 6.2 Implement D-4 and D-9; record the green run

## 7. Runbook, knowledge layer and checks

- [ ] 7.1 `docs/scorer-runbook.md` (D-10): every step with its command and pass condition; the review model line and the review log; the incumbent's review on the operator's Mac, codes only, recorded in `kits/solar-m061/incumbent/review.json`. The review part of this task runs before task 4.4
- [ ] 7.2 `README.md`, `CLAUDE.md` and `AGENTS.md` (identical): stack, where things live, how to run the tests, state; `openspec/project.md` stack line
- [ ] 7.3 `docs/decisions.md`: one row per accepted design decision and one for Fred's answers, using the existing table
- [ ] 7.4 `python -m unittest`, `openspec validate add-contest-scorer --strict`, `cmp CLAUDE.md AGENTS.md`, `git diff --check` green, with times [measured]; a search of the tree for any pilot key, seed, `heldout-map.json` or date map finds nothing

## 8. Staging run (owed, Fred, after the final merge and row 15's gate)

- [ ] 8.1 Runbook steps 1 to 5 on the scoring machine (step 4 builds the trusted image there); record each pass condition; stop if isolation fails
- [ ] 8.2 Recalibrate on that machine (task 4.4 there); if the limits move, refreeze them in a pull request merged before the draw, and record the new `kit.sha256`
- [ ] 8.3 Freeze the reviewed incumbent and kit at the merged commit; prepare 20 whole days, at least half plant-free, with the planted share and plants per unit chosen privately at the draw (Open Question 8); unmount; run; score; clean up; replay from the drive in a clean container
- [ ] 8.4 A second operator Fred authorises replays the record offline from the named commit and a copy of the drive (runbook step 9); record agreement
- [ ] 8.5 Keep the full records on the drive; put in the runbook, by pull request, only versions, `kit.sha256`, `set.sha256`, enforced limits, measured maxima, probe outcomes, each step's pass or fail and both replay agreements; mark any missing evidence owed. This run gates publication in row 32
