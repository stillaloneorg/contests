TDD: the executor writes the tests first and records the red run; the green suite ends each phase. Each scenario in `specs/contest-scoring/spec.md` has one test with its exact title (17 tests): kit in `tests/test_kit.py`; preparation in `tests/test_prepare.py`; validation, scoring and bootstrap in `tests/test_scoring.py`; the review gate, launcher refusals, the six sandbox probes, the flood test and the fixture replay with its re-score in `tests/test_sealed_run.py`. Use synthetic units and dummy truth only; never a pilot key or a real hidden set. Sandbox tests run against rootless Podman on a local Linux host with cgroup v2; where none exists they report "not run" and the phase is not green. Run `python -m unittest` once at the end of each phase.

Writer: the executor the integrator names at build time. The Claude session reviews the diff, runs the checks and commits. Every commit carries `Signed-off-by:`.

## 1. Proposal

- [x] 1.1 Read the row 31 prompt and its sources, decisions P1 to P79, and the pilot folders; recorded in `design.md` → Context
- [x] 1.2 Set up OpenSpec in `contests` (P78, 139a) as the first commit of `feat/add-contest-scorer--proposal`
- [x] 1.3 Write `proposal.md`, `design.md` (D-1 to D-13, Open Questions 3 to 7, Answers 1 and 2) and the `contest-scoring` spec
- [x] 1.4 `openspec validate add-contest-scorer --strict` green (2026-12-02)
- [x] 1.5 One cross-review round: Astra high (reviewer B) "reject", 19 findings: 16 accepted, 3 accepted in part, none rejected; Gemini Neon high not run (unavailable). Matrix in `design.md` → Cross-review; validation green again (2026-12-02)
- [x] 1.5.1 Second review (integrator's reviewer, "fix first", 12 findings): 11 fixes applied, finding 12 needed none; table in `design.md` → Second review; validation green (2026-12-02)
- [x] 1.5.2 Fred's answers to Questions 3 to 8 recorded (149a, P84); design fitted to the scoring machine, a 2012 MacBook Pro with 8 GB of RAM running Omarchy (D-14); tasks reordered so the machine is measured before any limit is set or frozen; validation green (2026-12-02)
- [x] 1.6 Pull request `feat/add-contest-scorer--proposal` → `feat/add-contest-scorer`

## 2. Gate: Fred

- [x] 2.1 Fred approved the proposal and accepted (a) on Questions 3 to 8, with the scoring machine named under Question 4 (149a, P84, 2026-12-02); answers recorded in `design.md`
- [x] 2.2 Fred checks the M061 files and their rights: lists which of `plants.py`, `inject.py`, `build.py` (packing), `score.py`, the incumbent's `detect.py`, the planet-check scripts and pilot 2's practice manifest may be released under Apache 2.0 or CC BY 4.0, and which stay private. Nothing is adapted before this list exists (Fred, 343a, 2026-12-04: all named files may be published)
- [x] 2.3 Proposal merged into `feat/add-contest-scorer`
- [x] 2.4 First hands-on task, Fred on the scoring machine, no agent and no repository code, once Omarchy, the `operator` and `runner` accounts and Podman are installed: record CPU model, cores and threads (`lscpu`), supported x86-64 levels (`/lib64/ld-linux-x86-64.so.2 --help`), `MemTotal` and `MemAvailable` with nothing else open, swap, free disk, kernel and Podman versions, `podman info` as `runner`, and whether `memory.peak` exists (D-14). Numbers only, no serial or host name. Task 3.3 sets the provisional limits from them; nothing is frozen (Fred, P258, 2026-12-04: i5-3230M, 2 cores/4 threads, x86-64-v2, 7.6 GB, about 5.6 GB available, cgroup v2 with cpu, memory, pids and `memory.peak`; Podman and the two accounts not yet installed, owner steps in the runbook)

## 3. Kit

- **Files:** `kits/solar-m061/*`, `scorer/prepare.py` (`kit` command), `tests/test_kit.py`.

- [x] 3.1 Verify the pilot 2 files before adapting them, by reading them and running them on synthetic units with dummy truth only (no pilot key is opened or copied); write one line each in the pull request: `plants.py` and `inject.py` against their docstrings; `score.py` matching; `build.py` packing; the planet-check recipe against `planet-check/final-output.txt`
- [x] 3.2 Write the test first and record the red run
- [x] 3.2.1 The kit fingerprint changes when a release file changes
- [x] 3.3 Adapt the released files into `kits/solar-m061/`; `excluded_days` from both pilots' day lists (dates only); write `practice.jsonl`, `kit.json` (provisional limits, D-5, checked against task 2.4's figures by the rules of D-14), `RULES.md`, `MANIFEST`; adapt the incumbent (Answer 7) to the exact output fields (Answer 5) and remove its debug file; record the green run and `kit.sha256`
- [x] 3.4 `practice.py` rebuilds the five practice days; record the time, bytes and that two rebuilds give identical digests (2026-12-04: 250 frames, 38.7 MB, fetched in 463 s; 255 packed files identical on two rebuilds); the 255 packed digests are recorded in `kits/solar-m061/practice.sha256` and `practice.py` refuses a rebuild that differs (2026-12-05), so another machine can check them

## 4. Trusted image and the sealed run

- **Files:** `sealed/Containerfile`, `sealed/requirements.lock`, `sealed/entry.py`, `sealed/run.py`, `tests/test_sealed_run.py`, `tests/probes/`.

- [x] 4.1 Build host: a Podman machine VM on the operator's Mac (Linux, rootless Podman, cgroup v2), where the executor runs the sandbox tests and the calibration of 4.4; phase 4 goes green there, and Fred's runbook step 5 confirms the probes on the scoring machine, which no agent touches. The VM is arm64 and faster than the scoring machine, so its timings and memory figures fix no limit (D-14). If the VM does not exist, stop and ask the integrator (owner step); install nothing without Fred's word
- [x] 4.2 Write the tests below first and record the red run
- [x] 4.2.1 A refused entry and an entry changed after review never start
- [x] 4.2.2 The launcher refuses to start when a limit is unavailable or private storage is mounted
- [x] 4.2.3 An approved test entry cannot reach the network
- [x] 4.2.4 The input mount and paths outside disposable scratch reject writes
- [x] 4.2.5 The entry cannot read the dummy key or the original unit
- [x] 4.2.6 The process ceiling stops excess children and teardown leaves none running
- [x] 4.2.7 CPU stays within quota and an over-time entry is terminated
- [x] 4.2.8 The memory ceiling terminates an over-limit entry without a score
- [x] 4.2.9 Flooding the result or either log stream hits the byte cap before parsing
- [x] 4.3 Implement D-3 and D-5; record the green run, the Podman and kernel versions, and whether `--log-driver=passthrough` and `memory.peak` work
- [ ] 4.4 Rehearse the calibration (Answer 3) on the VM, after the incumbent's review on the operator's Mac (task 7.1, moved before this step): run the incumbent on the five practice days in the sandbox and record per-day wall, CPU, peak memory, peak tasks, result and log bytes. This checks the procedure only; the limits stay provisional until task 8.2

## 5. Validation, scoring and the champion rule

- **Files:** `scorer/validate.py`, `scorer/score.py`, `tests/test_scoring.py`, `tests/fixture/`.

- [x] 5.1 Write the tests below first and record the red run
- [x] 5.1.1 A linked file, invalid schema or truncated result yields no score
- [x] 5.1.2 Empty output candidates score correctly on a plant-free unit
- [x] 5.1.3 Duplicate plant matches earn one recovery and each incurs the candidate cost
- [x] 5.1.4 A candidate on a known object is neither a recovery nor a charge
- [x] 5.1.5 An inconclusive bootstrap retains the champion
- [x] 5.2 Implement D-6 to D-8; record the green run

## 6. Preparation, record and replay

- **Files:** `scorer/prepare.py` (`freeze`, `draw`), `scorer/replay.py`, `scorer/result.v1.example.json`, `tests/test_prepare.py`, `tests/test_sealed_run.py` (replay), `tests/fixture/`.

- [x] 6.1 Write the tests below first and record the red run
- [x] 6.1.1 Hidden-set preparation requires frozen entry and kit digests (with dummy originals; no download in tests)
- [x] 6.1.2 Replaying the frozen fixture reproduces its score and safe result fields
- [x] 6.2 Implement D-4 and D-9; record the green run

## 7. Runbook, knowledge layer and checks

- [x] 7.1 `docs/scorer-runbook.md` (D-10): every step with its command and pass condition; the review model line and the review log; the incumbent's review on the operator's Mac, codes only, recorded in `kits/solar-m061/incumbent/review.json`. The review part of this task runs before task 4.4 (2026-12-04: incumbent approved, reason `none`, Muse Spark `muse-spark-1.3`, read-only and confined to the entry, the public kit and the checklist; `kit.sha256` now eb6c1530…)
- [x] 7.2 `README.md`, `CLAUDE.md` and `AGENTS.md` (identical): stack, where things live, how to run the tests, state; `openspec/project.md` stack line
- [x] 7.3 `docs/decisions.md`: one row per accepted design decision and one for Fred's answers, using the existing table
- [x] 7.4 `python -m unittest`, `openspec validate add-contest-scorer --strict`, `cmp CLAUDE.md AGENTS.md`, `git diff --check` green, with times [measured]; a search of the tree for any pilot key, seed, `heldout-map.json` or date map finds nothing (2026-12-04: 17 tests OK, 7 not run without Podman; validation, `cmp` and `--check` green)

## 8. Staging run (owed, Fred, after the final merge and row 15's gate)

- [ ] 8.1 Runbook steps 1 to 5 on the scoring machine (step 4 builds the trusted image there); record each pass condition; stop if isolation fails
- [x] 8.2 Calibrate on the scoring machine, the only calibration that freezes limits (Answer 3, D-14), with `scorer/calibrate.py` (runbook "Calibration (task 8.2)"): the incumbent on the five practice days; record per-day wall, CPU, peak memory, peak tasks, result and log bytes, and `numpy.show_runtime()` from the trusted image. Apply the memory and wall-time rules of D-14; if either fails, stop and ask Fred. Otherwise freeze the limits in `kit.json` by a pull request merged before the draw, regenerate `MANIFEST` and record the new `kit.sha256`
- [ ] 8.2.1 Before the draw, the second operator replays the fixture and the incumbent on the practice days on their machine; if any candidate byte differs from the scoring machine's, pin the code paths (D-14) in the pull request of 8.2
- [ ] 8.3 Freeze the reviewed incumbent and kit at the merged commit; prepare 20 whole days, at least half plant-free, with the planted share and plants per unit chosen privately at the draw (Answer 8); unmount; run; score; clean up; replay from the drive in a clean container; time the whole run
- [ ] 8.4 A second operator Fred authorises replays the record offline from the named commit and a copy of the drive (runbook step 9); record agreement
- [ ] 8.5 Keep the full records on the drive; put in the runbook, by pull request, only versions, `kit.sha256`, `set.sha256`, enforced limits, measured maxima, probe outcomes, each step's pass or fail and both replay agreements; mark any missing evidence owed. This run gates publication in row 32

## 9. Review fixes (PR 3 review `rev-add-contest-scorer`, 2026-12-05)

- [x] 9.1 Two-step replay (385b, Answer 9): `replay.py stage` as `operator`, `run` as `runner` with the drive unplugged and its check on, `score` as `operator` without containers; the all-zero UUID is refused; `operator` has no container user ids; design D-9 and D-10, the spec scenario and runbook step 8 updated; the replay test proves the entry step refuses while the drive is mounted
- [x] 9.2 Gate checks that no test could fail now each have a subtest: tampered, extra and linked unit files, scorer commit, trusted image, leftover container, drive appearing before the second unit, effective limits, `cpus` above 1, `wall_seconds` above 300, rootless
- [x] 9.3 The scorer commit is refused from a clone with modified tracked files; an `approved` review must carry reason `none`; the runner's `freeze.json` and `set.json` are written after the constant-time pass; draw's kit check and set-aside-before-match are tested
- [x] 9.4 Runbook: the hand-off folder `/srv/sa`, a venv for `runner`, the drive's UUID recorded once in `/srv/sa/drive-uuid` and proved against the mounted drive, every owner step as an exact command
