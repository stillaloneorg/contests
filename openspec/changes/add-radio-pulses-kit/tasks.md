TDD: the executor writes each test first and records the red run; the green suite ends each phase. Each scenario in `specs/radio-pulses-kit/spec.md` and `specs/contest-scoring/spec.md` has one test with its exact title, all in `tests/test_radio_kit.py` (9 tests). Each test is checked once by the mutation named beside it: apply it, see the test fail, revert, and write the result in the pull request. Synthetic units, fixture files and dummy keys only; never a real hidden set. The build starts after row 31's build is merged (its scorer, sealed run and runbook exist) and after Fred's rights check. Run `python -m unittest` at the end of each phase.

Writer: the executor the integrator names at build time. The Claude session reviews the diff, runs the checks and commits. Every commit carries `Signed-off-by:`.

## 1. Proposal

- [x] 1.1 Read row 31's approved change, row 32's approved design, the M072 fact sheet, verification and fix run with artefacts, the planning folders and the board decisions; recorded in `design.md` → Context
- [x] 1.2 Measure one Catalog 2 file and a throwaway prototype (packing, one train, a train search); figures in Context, nothing committed
- [x] 1.3 Write `proposal.md`, `design.md` (D-1 to D-14, Open Questions 1 to 4), the `radio-pulses-kit` spec and the `contest-scoring` delta
- [x] 1.4 `openspec validate add-radio-pulses-kit --strict` green
- [x] 1.5 One review round each: Astra high "reject" (15 findings, 14 accepted, 1 in part) on the first draft; Grok "approve with fixes" (9 findings, 7 accepted, 1 in part, 1 rejected) on the revised draft; matrix in `design.md` → Cross-review; validation green again
- [x] 1.6 Pull request `feat/add-radio-pulses-kit--proposal` → `feat/add-radio-pulses-kit` (contests pull request 2)
- [x] 1.7 Fred's answers recorded (task 2.1); one re-read round each on the whole proposal: Astra high "reject" (8 findings, 7 accepted, 1 rejected), then Grok "approve with fixes" on the text with Astra's fixes (10 findings, all accepted); matrix in `design.md` → Cross-review; validation green again

## 2. Gate: Fred

- [ ] 2.1 Fred approves the proposal. His answers to Questions 1 to 4 (360.1a to 360.4a, P255 and P256, 2026-12-04) are recorded in `design.md` → Answers
- [ ] 2.2 Fred's rights check: CHIME/FRB Catalog 2 under CC BY 4.0 with its citation, and the fact sheet's `unit.py` for the incumbent under Apache 2.0. Nothing is adapted before his answer
- [ ] 2.3 Proposal merged into `feat/add-radio-pulses-kit`; row 31's build merged

## 3. Kit

- **Files:** `kits/radio-m072/*`, `requirements-host.lock`, `tests/test_radio_kit.py`, `tests/fixture/radio/`.

- [ ] 3.1 Write these tests first and record the red run:
- [ ] 3.1.1 The radio kit declares every field the scorer and the site read. Mutation: delete `round_units` from `kit.json`
- [ ] 3.1.2 Packing writes only the normalised array and hides the source. Mutation: skip the second normalisation (D-3 step 5), so the planted unit's channel medians move off 0
- [ ] 3.1.3 Injected trains follow the published distribution. Mutation: draw the period from 2 ms instead of max(4 ms, 2 × width)
- [ ] 3.1.4 The practice loader rebuilds identical units and plants them reproducibly. Mutation: skip the digest check
- [ ] 3.1.5 The incumbent finds a bright train and stays quiet on noise. Mutation: raise the peak threshold from 4 to 40 σ
- [ ] 3.2 Implement D-2 to D-4 and D-7 (`source.py`, `pack.py`, `plants.py`, `practice.py`, `RULES.md`, `kit.json` with the limits of Answer 4, `MANIFEST`); write `practice.jsonl` by the published rule from the CANFAR listing, recording each skipped burst and its reason code
- [ ] 3.3 Write `incumbent/detect.py` (D-6). Before its first run, tests included, the incumbent's review on the operator's Mac, codes only, in `incumbent/review.json` (row 31 D-3); a new review whenever its bytes change. Then record the green run and `kit.sha256`
- [ ] 3.4 Fetch and pack the 50 default practice units twice into fresh folders; record time, bytes and that the digests match

## 4. Scorer reads the kit

- **Files:** `scorer/formats.py`, `scorer/validate.py`, `scorer/score.py`, `scorer/prepare.py`, `tests/test_radio_kit.py`.

- [ ] 4.1 Write these tests first and record the red run:
- [ ] 4.1.1 Train candidates are validated and matched by the published rule. Mutation: change the hit comparison from `<=` to `<` (the time exactly 1.5 ms off stops hitting)
- [ ] 4.1.2 The radio draw keeps practice bursts out and private material on the drive. Mutation: drop the practice exclusion from the pool
- [ ] 4.1.3 Two kits score the same counts by their own cost rules. Mutation: make the bootstrap always divide the candidate term by U
- [ ] 4.2 Implement D-5 and D-8: the format table, the cost rule and the kit source interface; record the green run and that row 31's whole suite stays green unchanged

## 5. Round size, practice recall and runbook

- **Files:** `kits/radio-m072/roundsize.py`, `docs/scorer-runbook.md`, `tests/test_radio_kit.py`.

- [ ] 5.1 Write the test first and record the red run:
- [ ] 5.1.1 The round size is the smallest grid size that reaches the power. Mutation: require 81 of 100 instead of 80
- [ ] 5.2 Implement D-10; record the green run
- [ ] 5.3 On the build VM, in the sealed run, the reviewed incumbent on the 200 practice units plant-free and with one train each at seed 72 (400 runs); record its recall per bin and candidates per unit. If its overall recall is under 30% (this proposal's choice: below it the incumbent is too weak to stand as the kit's baseline), stop and ask the integrator. Then `roundsize.py`; record `round_units`, `round_power` and the time taken
- [ ] 5.4 Runbook: the radio draw (source, pause between files, refusals, `pool_exhausted`), the calibration of D-9 and the round-size figures; `LICENSE-CONTENT.md` attribution; `README.md`, `CLAUDE.md`, `AGENTS.md` (identical) and `docs/decisions.md`
- [ ] 5.5 `python -m unittest`, `openspec validate add-radio-pulses-kit --strict`, `cmp CLAUDE.md AGENTS.md`, `git diff --check` green, with times [measured]; a search of the tree finds no `.h5` or `.npy` file, no key, no hidden-set seed and no host map (the public practice and bootstrap seeds in `kit.json` are expected)

## 6. Calibration on the scoring machine (Fred, after the build is merged)

- [ ] 6.1 Fetch the practice set on the scoring machine; run the incumbent on the 200 units in the sealed run; record per-unit wall, CPU, peak memory, peak tasks, result and log bytes, and the end-to-end seconds per unit with container start. If the longest unit exceeds 20 s, stop and ask Fred (D-9)
- [ ] 6.2 Freeze the limits of Answer 4 (30 s and 1 GiB per unit, one CPU), write `round_units`, `round_power` and `round_hours` into `kit.json` by a pull request, regenerate `MANIFEST` and record the new `kit.sha256`; state the number of challengers a week the machine carries at the frozen size after the champion, the kit incumbent, replay and practice scoring, from 6.1's measured times. Row 32 announces no contest on this kit, practice included, before this merge
