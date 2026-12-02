## Why

A detector contest ranks programs, not answers, and its hidden set must never exist where an entry or an agent can reach it. The first solar pilot showed both failures: a networked hunter identified all 20 dates and every planted dot in 32 minutes, and a key in a mode-000 folder was one `chmod` away from two sandboxed agents [measured: `06-pilot/solar-M061/pilot-results.md`, "Exposure check"]. The second pilot froze entries before planting and scored them under a local sandbox profile, but on the lead's Mac, with no plant-free units, no output checks and no replay [measured: `06-pilot/solar-M061-2/pilot-results.md`, "Design"]. Decision 206 moves scoring to a dedicated scoring machine running Omarchy (a 2012 MacBook Pro with 8 GB of RAM, P84), on a guest network, with an agent review of every entry and a container with no network, no privileges and hard limits. Row 32 cannot publish standings until one frozen kit has been scored that way and another operator has reproduced the score from a named code version (decision 207).

## What Changes

- **One frozen kit, solar M061** (P78, 140a), in `kits/solar-m061/`: the published plant distribution and injector, the packer, a reproducible loader and public manifest for the plant-free practice days (no imagery in the repository), the known-object overlay producer, the reviewed incumbent detector, the rules and one `kit.json` holding the unit format, match rule, λ = 0.5, bins, bootstrap method and the limits block. An ordered `MANIFEST` lists every release file with its SHA-256; `kit.sha256` is the SHA-256 of `MANIFEST`, 64 lowercase hex characters as row 05's `validateProject` requires.
- **Entry contract.** One source file, `detect.py`, run as `python detect.py DAYDIR OUT.json` on one unit, with the Python, NumPy, SciPy and Pillow of a trusted image. No entrant image, no install step, no download.
- **Agent review.** An agent reads the entry and the public kit on the operator's Mac, never on the scoring machine, confined to a folder holding only those files, without running or importing them, and writes a review record of codes only (verdict, reason code, model, version) bound to the entry's SHA-256. A missing approval or changed bytes stop the run.
- **Private preparation** on the scoring machine, which no agent touches: a freeze record of entry, kit and image digests comes first; then a fresh secret seed, unseen whole days, at least as many plant-free units as planted (the exact split and plants per unit stay private, Answer 8), packed alike with one constant time on every file, and a key. Originals, seed, key, date map and overlay live on one removable drive that is never mounted while an entry container exists.
- **Sealed run.** Rootless Podman (Answer 4), one container per unit: non-root, all capabilities dropped, no privilege escalation, no network, no hosts or DNS file, read-only root, the unit bound read-only, a size-capped in-memory scratch for output, caps on CPU, memory, tasks, wall time and output bytes. A missing limit refuses the run; a breach kills the container and discards the unit.
- **Validation and scoring outside the container.** The result comes back as bytes on the container's output stream, collected inside from a regular file without following links, capped before parsing, then checked field by field. Score = plants recovered − 0.5 × mean counted candidates per unit over all units, candidates on known objects excluded; recoveries by brightness, length, speed and curvature. A challenger replaces the champion only when a paired bootstrap over units says so.
- **Result record and replay.** One versioned JSON record per scored entry; an offline command replays a record from the named commit and the same private inputs and compares its deterministic fields. A public fixture replays anywhere.
- **Fred's runbook** in `docs/scorer-runbook.md`: isolation and personal-data checks that stop before any private data arrives, the review log, preparation, run, scoring, replay and clean-up.

Not built here (row 32): pull-request intake, rounds, standings, project entries, publication, forwarding candidates for checking. No public solar contest, no Cloudflare component, no second kit, no registry write.

## What Fred should know

- Before the build adapts anything, you check the M061 files and their rights and list which may be released and which stay private (task 2.2). The pilot keys and seeds in the planning folder are never copied.
- The proof needs your hands on the scoring machine: Omarchy with no personal data and no agent, the guest network, Podman, one removable drive for private material, and the staging run itself. Nothing is bought or registered.
- The reproduction row 32 waits for is a second operator's offline replay from the named commit and a copy of the private drive. You name that person; until then the proof is owed.
- Your manual steps per run. Per entry: the review on your Mac, and the bundle and review record carried to the scoring machine by USB. Per set: freeze, draw (about 70 minutes of fetching), unmount, run, mount, score, save the image archives and candidates to the drive, replay, clean up; once, find the second operator. About 3.5 to 5 hours of machine time for 20 days on the 2012 machine [estimated: design, D-14], most of it unattended. Row 32 inherits this load every round.
- The scoring machine is your 2012 MacBook Pro with 8 GB of RAM (149a). Its single core is about 3 to 5 times slower than the Mac the pilots ran on [estimated: design, D-14]. Your first hands-on task measures it (task 2.4). If the incumbent cannot keep within the published 300 s per day with headroom, or within the memory left beside the system, the calibration stops and you decide.
- A kernel escape from the container is the residual risk; the review, the dedicated runner account, the unmounted private drive and the empty machine bound it (design, Threat model).

## Capabilities

### New Capabilities

- `contest-scoring`: the frozen kit and its fingerprint, the entry contract, the review gate, private preparation, the sealed run, result validation, the score and the champion rule, the result record and replay.

### Modified Capabilities

None. `openspec/specs/` is empty in this repository.

## Impact

- **New files (build):** `kits/solar-m061/` (`RULES.md`, `kit.json`, `plants.py`, `inject.py`, `pack.py`, `practice.py`, `practice.jsonl`, `overlay.py`, `incumbent/detect.py`, `incumbent/review.json`, `MANIFEST`); `sealed/` (`Containerfile`, `requirements.lock`, `entry.py`, `run.py`); `scorer/` (`prepare.py`, `validate.py`, `score.py`, `replay.py`); `tests/` (`test_kit.py`, `test_scoring.py`, `test_prepare.py`, `test_sealed_run.py`, `probes/`, `fixture/`); `docs/scorer-runbook.md`.
- **Edited at build:** `README.md`, `CLAUDE.md` and `AGENTS.md` (identical: stack, where things live, state), `docs/decisions.md`, `openspec/project.md` (stack line).
- **Not touched:** `site`, `index`, `index-staging`, `archive`, `benchmark`, hosting, Cloudflare. No shared file with parallel rows.
- **Depends on:** row 05's `kit.sha256` format (read only). Row 15's slice gate before the staging run (P75 opens this proposal before it).
- **Outside the repository (Fred):** the M061 files and rights check; the scoring machine, guest network, Podman and removable drive; the staging run.
