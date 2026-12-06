## Context

Row 31 proves one sealed scorer on one frozen kit before row 32 opens rounds. `contests` holds only the skeleton at `cce72fc` (no code, tests or deployment); OpenSpec was set up as the first commit of this branch (P78, 139a). The facts below were read on 2026-12-02.

| Fact | Where | Consequence here |
| --- | --- | --- |
| The planning copies hold more than reports and prompts: `solar-M061-2/lead/` has `plants.py`, `inject.py`, `build.py`, `score.py`, `baseline.py`, `score.sb` and the pilot's key and seed; each agent folder has its `detect.py`. No imagery is kept. | `06-pilot/solar-M061/`, `06-pilot/solar-M061-2/` (listed 2026-12-02) | The build adapts these files after Fred's rights check (task 2.2). The pilot keys and seeds stay where they are, are never copied, and those sets are never reused. |
| `score.py` counts a dot recovered when one candidate has at least min(5, length − 1) positions within 2.0 px in the same frames; every candidate counts against the day, matched or not; a missing output becomes an empty list; `frames` and `xy` are paired with `zip`, so a length mismatch is silently truncated; nothing checks types, bounds or duplicates; there is no overlay. | `solar-M061-2/lead/score.py` | Match and cost are kept (D-7). A missing or invalid output now voids the entry (D-6). |
| `plants.py` draws brightness 2 to 4σ (two thirds) or 4 to 6σ, 5 to 15 frames, 1 to 60 px/h log-uniform, ≥ 0.75 px/h from the stellar drift, 40% curved (sagitta 2 to 8 px), ±25% flicker, Gaussian σ 0.9 px, 60 to 235 px from (255.5, 255.5), away from pixels ≥ 235, and with its first position ≥ 15 px from the first positions of the unit's other dots (later positions are not checked). `build.py` blanks `[480:, :190]`, renames frames `frame_NNN.jpg`, writes `times.json` in hours, and re-encodes every frame at JPEG quality 95. | `solar-M061-2/lead/plants.py`, `build.py` | The kit carries both, verified first, with that separation rule as written. Plants also keep 15 px from known objects in every shared frame (D-4). |
| Every held-out day of pilot 2 carried four dots; there were no plant-free days. Held-out days had 63 to 110 frames, 968 frames over 10 days [measured: 1,218 frames less 250 practice frames]. | pilot 2, "Design"; `lead/days.json` | The proof leaves at least as many units plant-free as planted (decision 123, engine item 4); the exact split is private (Answer 8). |
| No bootstrap script is in `lead/`; only its output `ranking-stats.txt`. | `solar-M061-2/lead/` | The resampling method is new and fixed here (D-8). |
| Entry A (Sol) scored +20.4: 23 of 40 dots, 5.2 candidates per whole day (max 10), 58 s per day mean and 75 s max. The movers baseline scored −193.2 at 388 candidates per day (max 729). Entry D was slowest, 265 s on one day. All ran single-threaded on the lead's Mac. | pilot 2, "Results" | Answer 7 names the incumbent. Wall time keeps the published 300 s rule (D-5); the slower scoring machine may not meet it (D-14). |
| A writes `note` and an `OUT.json.debug` file; the movers baseline writes `n_frames`, `n_tracks`, `v_star`, `runtime_s` and per-candidate `n`, `vx`, `vy`, `rms`. A is 35,367 bytes, D 50,212 [measured]. | `agent-A-sol/detect.py`, `lead/baseline.py`, pilot 2 `outputs/` | Whichever is the incumbent is adapted to the exact fields (Answer 5). |
| A planet's predicted position falls within 2.0 px median, 5.0 px worst, of its image at 512 px, after measuring the Sun centre per frame and a per-day rotation from star drift; label rule: within about 8 px in 3 or more frames. Without the rotation, half the days were off by 10 to 25 px. | pilot 2, "Planet check"; `solar-M061-2/planet-check/` | The overlay producer follows this recipe and is verified first (D-4). |
| `validateProject` accepts `kit` only when `kind` is `contest` and requires 64 lowercase hex characters. Solar launches as a checking project (decision 149, R080). | site `src/registry/validate.ts:103-108` at `origin/main` | `kit.sha256` uses that format. The proof writes nothing to `index` (prompt). |
| The scoring machine is a 2012 MacBook Pro with 8 GB of RAM running Omarchy: a 2012 mobile Intel Core i5 or i7 of the Ivy Bridge generation (x86-64 with AVX, without AVX2 or FMA), two or four cores. The pilots ran on the lead's Mac, whose model the pilot report does not record; the operator's Mac, which hosts the build VM, is arm64 [measured]. | Fred, 149a (P84); CPU family from Apple's and Intel's published specifications for the 2012 models | Every limit and figure is checked against that machine (D-14), and the first hands-on task measures it before any limit is set (task 2.4). |
| The pilot sandboxes were a Codex workspace sandbox, Claude Code's sandbox and a macOS seatbelt profile; both agent sandboxes allowed writes under `/tmp`. | pilot 1 "Exposure check"; `lead/score.sb` | None is carried. The container is the boundary (D-5), and the key is absent from the host's mounts during runs (D-4). |

Planning sources read: the row 31 prompt; `12-plan/README.md`, `00-brief.md`, `plan-final.md` (rows 05, 15, 31, 32, 34); `08-brainstorm/contest-engine.md`; `08-brainstorm/decisions-2026-11-28.md` (55, 56, 58, 59, 123, 145 to 150, 185, 188, 190, 206, 207, 213, 214, 218, 219); both pilot reports and prompts; walkthrough R018, R062, R079 to R081, R097; board decisions P1 to P79 and `14-panel/comum-executoras.md`; in `site`, `openspec/AGENTS.md`, `openspec/project.md`, row 05's design, `src/registry/validate.ts`.

## Goals / Non-Goals

Goals: an entry is a reviewed program that never meets the hidden set outside a sealed container; the hidden set exists only after the entry is frozen; scoring happens outside the container on validated, size-capped output; one score formula; a result another operator reproduces from a named commit.

Non-goals (row 32): pull-request intake, rounds and their timing, standings, project entries, publication, forwarding candidates for checking (R081: a candidate earns no lead status here). Also out: a public solar contest, any Cloudflare component, a contest framework, a second kit, any registry write.

Left out to keep the change small: entries of more than one file (one `detect.py` covers every pilot entry; D's 50,212 bytes embedded A whole); a challenger on the proof's hidden set (the bootstrap is proven on the fixture; row 32's first round compares real entries); parallel units (one container at a time keeps measurements clean); an image registry (the image travels as an archive in private storage); an encrypted store (a removable drive that is unmounted during runs is enough for one operator); round size and cadence (row 32).

## Decisions

### D-1. Repository layout and stack

```
kits/solar-m061/   RULES.md kit.json plants.py inject.py pack.py practice.py practice.jsonl
                   overlay.py incumbent/detect.py incumbent/review.json MANIFEST
sealed/            Containerfile requirements.lock entry.py run.py
scorer/            prepare.py validate.py score.py replay.py
tests/             test_kit.py test_scoring.py test_prepare.py test_sealed_run.py probes/ fixture/
docs/              scorer-runbook.md
```

Python 3.12. The kit, `sealed/entry.py` and `scorer/prepare.py` use NumPy, SciPy and Pillow at the versions in `sealed/requirements.lock`, installed with `--require-hashes`, in the trusted image and in one host virtual environment. `scorer/validate.py`, `score.py` and `replay.py` use the standard library only, so a reader re-scores without NumPy and results do not move with a library version. Tests run with `python -m unittest`. Podman runs the containers (Answer 4).

### D-2. The frozen kit and its fingerprint

- **Release files** (after Fred's rights check, task 2.2): `plants.py` and `inject.py` from pilot 2, verified against their docstrings and pilot 2's results before adaptation; `pack.py` (label blanking, renaming, `times.json`, JPEG quality 95, from `build.py`); `practice.py` and `practice.jsonl` (URL, bytes and SHA-256 of the 250 frames of pilot 2's five practice days, `lead/manifest.jsonl`), which fetch the frames, check each digest and pack them; `overlay.py`; `incumbent/detect.py` and its review record; `RULES.md`; `kit.json`. No imagery is committed; the loader rebuilds practice units byte for byte with the pinned Pillow.
- **`kit.json`** freezes: unit format (512 × 512 grey JPEG frames `frame_NNN.jpg` sorted by name, `times.json` with hours from the first frame); match rule (`min(5, length − 1)` positions within 2.0 px in the same frames) [pilot 2 rule: `solar-M061-2/pilot-results.md`, "Design"]; λ = 0.5 [same source]; overlay rule (3 positions within 8.0 px) [pilot 2, "Planet check"]; bins (D-7); `excluded_days`, the 35 source days of both pilots [measured: pilot 1 `days.json` 20, pilot 2 `days.json` 15], which are public; the rule that at least as many units are plant-free as planted, and nothing more about the make-up (Answer 8); bootstrap (D-8); the limits block (D-5).
- **`MANIFEST`**: one line per release file, `<sha256>  <path>`, sorted by path, `MANIFEST` itself excluded. **`kit.sha256`** = SHA-256 of the bytes of `MANIFEST`, 64 lowercase hex characters (row 05's format). `scorer/prepare.py kit` checks every listed digest, refuses a file present but unlisted, and prints `kit.sha256`. Any change to a release file changes `MANIFEST` and so `kit.sha256`.

### D-3. Entry contract and the review gate

- **An entry** is one UTF-8 file `detect.py`, at most `limits.entry_bytes`, run as `python detect.py DAYDIR OUT.json` with the trusted image's Python and packages and the standard library. It must be deterministic: the same unit gives the same bytes. No entrant image, `requirements` file, install hook or download; there is no network to download from.
- **The image.** `sealed/Containerfile` builds the trusted image from a base image pinned by its multi-architecture index digest, from a distribution built for baseline x86-64 (Debian-based `python:3.12-slim`; never one that requires x86-64-v3, D-14), installs `requirements.lock` with hashes, adds `sealed/entry.py`, and sets user 65534. For each entry, `run.py` builds a one-layer image `FROM` the trusted image's id with `COPY detect.py /entry/detect.py`, with `--network=none` and `--pull=never`. The record names both image ids (the SHA-256 of each image's configuration). The trusted image is built once, on the scoring machine, from the pinned `Containerfile` (runbook step 4), so it has that machine's architecture; its id goes into `freeze.json` and its archive onto the drive (D-4). No other build of it is used.
- **The review.** An agent on the operator's Mac, given a folder with only the entry and the public kit and confined to it by its sandbox or allowed-paths setting, reads them with file-reading tools only (no shell, no interpreter) and checks for: embedded answers or data blobs; concealed or obfuscated code (encoded strings, `exec`, `eval`, `compile`, `__import__`, `marshal`, `pickle`, `ctypes`); network, socket or DNS use; file access outside `DAYDIR`, `OUT.json` and its own scratch; subprocesses, threads or processes beyond one; resource abuse; any deviation from the interface. It answers `approved` or `refused` with one reason code from a fixed list (`none`, `embedded_data`, `obfuscation`, `network`, `file_access`, `processes`, `resources`, `interface`); any free-text note stays in the operator's private notes, never in a repository. The review record, `review.json`, holds only `{"entry_sha256", "verdict", "reason_code", "model", "model_version", "checklist": "<sha256 of the runbook's review section>"}`; it is all that is published of a review. Fred's runbook names the review model in one line and logs every review (D-10). Project entries get the same review. The reviewer can read only public inputs and write only codes, so a prompt injection in the source can at worst approve an entry, which the sandbox still contains.
- **The gate.** `run.py` takes the entry, its review record and a set folder. Before building anything it refuses when the review record is missing, its verdict is not `approved` or its reason code is not `none`, it lacks a model or version, or its `entry_sha256` differs from the SHA-256 of the entry's bytes (status `refused`, reason `not_approved` or `changed_after_review`); and when the set's `freeze.json` does not list this entry's digest and this review record's digest, or the kit, trusted image id or scorer commit present differ from the freeze, or a packed file differs from `set.json` (status `refused`, reason `not_frozen`). The image is built from the checked bytes, copied to a private build folder first. Review records come only from Fred's bundle (D-10), never from an entrant.

### D-4. Private preparation (scoring machine only)

1. **Freeze.** `prepare.py freeze` writes `freeze.json`: kit name, `kit.sha256`, entry SHA-256 of every entry to be scored on the set, review record digests, trusted image id, scorer commit, time. It refuses an entry without an approved matching review (verdict `approved` with reason code `none`), and a clone whose tracked files differ from that commit, as does `run.py`.
2. **Draw.** `prepare.py draw` refuses without `freeze.json`. It generates a 128-bit seed with `secrets`, never printed, and draws unseen whole days from the SOHO LASCO C3 512-px archive: at least 50 frames, not in `practice.jsonl` or `excluded_days` [pilot 1: 0 of 43 days before 2009 reached 50 frames]. At least half the units are plant-free. The planted share and the range of plants per planted unit are private arguments of the draw, chosen by the operator and recorded only in the key; the code holds no default for either (Answer 8). It downloads the originals one at a time with a pause, records URL, bytes and SHA-256, and fetches the Horizons tables for the overlay.
3. **Plant and pack.** For each unit, the overlay (planet tracks per frame, `overlay.py`); for planted units, the drawn number of plants from `plants.py` that also keep 15 px from every overlay position in their frames; every unit blanked, renamed `uNN` in a seeded shuffle, frames renamed, re-encoded at quality 95 whether planted or not, with relative times only. Every unit is planted and encoded in memory first; then one pass writes every file of both copies (step 4) in a seeded shuffled order, and a last pass, in a fresh shuffled order, sets the access and modification times of every packed file and folder to one constant (0, the Unix epoch), so file times, change times and inode order do not show which units took longer to prepare.
4. **Write.** To the removable drive: originals, seed, key (`{unit: {planted, plants: [{track, amp_sigma, length, speed_px_h, curved}], overlay: [{object, track}]}}`), date map, Horizons tables, the trusted image archive (`podman save --format oci-archive`), `freeze.json`, the entries and review records named in it, `set.json` and a copy of the packed units. To the runner's folder on the internal disk: the packed units only. After the run, Fred adds each entry image's archive and the validated candidates to the drive, so replay works after clean-up. The two accounts hand files over only through `/srv/sa` (group `sa`, mode 2770), never through a home. **`set.sha256`** = SHA-256 of `set.json`, which lists, sorted by path, `<sha256>  <path>` for every packed file and for `key.json`, plus the SHA-256 of `freeze.json`. Only this fingerprint leaves private storage.
5. **Unmount** and unplug the drive. `run.py` refuses to start while a filesystem with the drive's UUID is mounted anywhere (D-5). The UUID is configured once: read from the mounted drive into `/srv/sa/drive-uuid` (runbook step 5) and passed from that file on every run; a UUID that is not a well-formed ext4 UUID, or is all zeros, is refused, since it would match no drive.

Practice truth is separate: practice days carry no plants, and entrants make their own with `inject.py`.

### D-5. The sealed run

One container per unit, one at a time, started by `run.py` as the dedicated local account `runner` (rootless Podman), never as the `operator` account, which alone can read the private drive:

```
podman create --name sa-<run>-<unit> --label stillalone.run=<run>
  --network=none --no-hosts --read-only --user=65534:65534
  --read-only-tmpfs=false --ipc=none
  --cap-drop=all --security-opt=no-new-privileges
  --cpus=<cpus> --memory=<memory> --memory-swap=<memory> --pids-limit=<tasks>
  --tmpfs=/out:rw,size=<scratch_bytes>,mode=1777,nosuid,nodev,noexec
  --mount=type=bind,src=<unit dir>,dst=/in/<unit>,ro=true
  --env=OMP_NUM_THREADS=1 --env=OPENBLAS_NUM_THREADS=1 --env=PYTHONDONTWRITEBYTECODE=1
  --env=TMPDIR=/out --env=HOME=/out --log-driver=passthrough
  <entry image id> python /sealed/entry.py
podman inspect sa-<run>-<unit>      # effective limits must equal kit.json
podman start --attach sa-<run>-<unit>
```

- **Mounts:** the unit read-only at `/in/<unit>`, so a detector that reports its folder's name reports the unit name, and the in-memory `/out`; no other bind of host data and no other writable mount. `--no-hosts` stops Podman writing `/etc/hosts`, and with `--network=none` Podman writes no `/etc/resolv.conf` (Podman 6 refuses `--dns=none` with it; decision 14); the runtime files it still provides (`/etc/hostname`, `/run/.containerenv`) are not writable by user 65534, which the write probe checks. `--read-only-tmpfs=false` stops Podman adding writable `/tmp`, `/var/tmp` and `/run`; `--ipc=none` removes `/dev/shm`. No host-writable bind, no runtime socket, no home, no credentials, no originals, no key. The default seccomp profile stays on.
- **Before starting**, `run.py` refuses with reason `limit_unavailable` when any limit in `kit.json` is missing, not a number or outside its allowed range (every limit strictly positive; `cpus` at most 1.0; `wall_seconds` at most 300), or when `podman info` does not report cgroup v2 with the `cpu`, `memory` and `pids` controllers delegated to `runner`; and with reason `private_mounted` when a filesystem with the drive's UUID is mounted, or when `runner` has any container at all; it repeats this check before each unit's `podman create`. It creates the container, reads its effective CPU, memory, swap and task limits with `podman inspect`, and starts it only if they equal `kit.json`.
- **Inside**, `sealed/entry.py` (trusted, read-only, PID 1) runs `python /entry/detect.py /in/<unit> /out/result.json` with the entry's stdout and stderr on the container's stderr, waits for it, then kills every other process in the container (`kill(-1, SIGKILL)` from PID 1, which spares itself), then opens `/out/result.json` with `O_NOFOLLOW | O_NONBLOCK`, requires on the open descriptor a regular file with one link and at most `limits.result_bytes`, and copies it to the container's stdout. An entry that kills or writes through the collector can only spoil its own result. Its exit code tells `run.py` which of these failed (entry exit code, no result, not a regular file, too large). When it exits, the kernel ends every process left in the container.
- **Outside**, `run.py` reads stdout up to `result_bytes` + 1 and stderr up to `log_bytes` + 1; one byte over kills the container. It kills it at `wall_seconds`. Afterwards it reads `OOMKilled` and the exit code, then always runs `podman rm -f` and checks that no container with the run's label remains. A breach discards the unit's output.
- **Limits** (`kit.json` → `limits`), provisional until measured on the scoring machine (Answer 3, D-14): `cpus` 1.0 and `wall_seconds` 300 [pilot 2 prompt: one process, one thread, under 5 minutes per whole day]; `tasks` 32, `memory` 3 GiB, `scratch_bytes` 64 MiB, `result_bytes` 1 MiB, `log_bytes` 1 MiB, `entry_bytes` 256 KiB [estimated: this proposal, `memory` fitted to 8 GB of RAM (D-14); the pilots give no RAM, task or byte ceiling]. Total output per unit is at most `scratch_bytes` + `log_bytes`. The in-memory `/out` is charged to the container's memory cap, so it sits inside `memory`, not on top of it. The task cap counts threads, which environment variables do not.
- **Measured per unit** and kept in the record's `measured` block: wall seconds, CPU seconds (`cpu.stat`), peak memory (`memory.peak`), peak tasks (sampled `pids.current`), result and log bytes.
- **Statuses.** The first failing unit stops the entry: `timeout` (wall time), `limit` (memory, result, log or scratch bytes), `invalid` (non-zero exit, missing or non-regular result, failed validation). Each carries a reason code from a fixed list and the unit name, never text taken from the entry's output; none has a score. Entry logs and validated candidates stay in the runner's private folder.

### D-6. Validating one result per unit

In order, before any score: bytes at most `result_bytes`; UTF-8; one JSON value parsed with duplicate keys refused and `NaN`/`Infinity` refused; an object with exactly `day` and `candidates`; `day` equal to the unit name; `candidates` a list, possibly empty. Each candidate is an object with exactly `frames`, `xy` and `score`: `frames` a non-empty list of distinct integers (booleans refused) in increasing order, each from 0 to the unit's frame count − 1; `xy` a list of the same length, each a pair of finite numbers with 0 ≤ x < 512 and 0 ≤ y < 512; `score` a finite number. Any failure: status `invalid` with a reason code from a fixed list and the schema path of the first failing check (`candidates[3].xy`); an unknown field gives `unknown_field` with the path of its object, never the field's name or any other entrant text. Under Answer 5 (a) a `note` field fails as an unknown field.

### D-7. External scoring

After every container of the run is removed, Fred mounts the drive and runs `score.py` on the scoring machine with the key and the validated candidates.

- **Overlay first.** A candidate with at least 3 positions within 8.0 px of one overlay track in the same frames is set aside: it neither matches a plant nor counts as a candidate.
- **Matching.** A plant is recovered when at least one remaining candidate has at least min(5, length − 1) positions within 2.0 px of it in the same frames, distance by `math.hypot`, at most inclusive. Each plant counts once; one candidate may recover more than one plant.
- **Score** = R − λ × C / U, where R is plants recovered over all units, C the remaining candidates over all units, matched or not, U the number of units, plant-free units included; λ = 0.5. A plant-free unit with an empty list adds 0 to R and C and 1 to U.
- **Bins**, as `recovered/of` from the key: brightness [2, 3), [3, 4), [4, 6] σ; length 5–7, 8–10, 11–15 frames; speed < 5, 5–20, ≥ 20 px/h; curved, straight [bins of `solar-M061-2/lead/score.py`].
- Recorded values are rounded with Python's `round(x, 4)`; comparisons use unrounded values.

### D-8. Champion and challenger

Per unit i, each entry has r_i (plants recovered) and c_i (remaining candidates) on the same set. One resample draws U unit indices with replacement with `random.Random(seed).randrange(U)`, in order, from one generator for the whole run; its score difference is (Σr − λΣc/U) of the challenger minus the same for the champion. B = 10,000 resamples, seed 31 [this proposal's choice; public in `kit.json`]. The differences are sorted (zero-based); a bound at probability p is d[ceil(p × B) − 1] (nearest rank). Under Answer 6 (a) the interval is d[249] to d[9749] (two-sided 95%). The challenger replaces the champion only if the lower bound is above 0; otherwise the record says `retains`. With no champion the record says `no_champion` and nothing is computed. The proof runs the incumbent alone.

### D-9. Result record and replay

`result.v1` (one JSON object; example in `scorer/result.v1.example.json` at build):

```json
{"schema": "result.v1", "status": "scored", "reason": null,
 "kit": "solar-m061", "kit_sha256": "<64 hex>", "scorer_commit": "<40 hex>",
 "entry_sha256": "<64 hex>", "review": {"record_sha256": "<64 hex>", "model": "…", "model_version": "…"},
 "image": {"trusted": "sha256:<64 hex>", "entry": "sha256:<64 hex>"},
 "set_sha256": "<64 hex>", "limits": {"cpus": 1.0, "wall_seconds": 300, "…": "…"},
 "units": 20, "plants": 40, "recovered": 23, "candidates": 52, "set_aside": 0, "score": 21.7,
 "bins": {"brightness": {"2-3": "4/12"}, "length": {}, "speed": {}, "curved": "4/13", "straight": "19/27"},
 "candidates_sha256": "<64 hex>",
 "bootstrap": {"champion": null, "resamples": 10000, "seed": 31, "interval": null, "conclusion": "no_champion"},
 "measured": {"wall_s_max": 0.0, "cpu_s_max": 0.0, "memory_peak_max": 0, "tasks_peak_max": 0, "result_bytes_max": 0, "log_bytes_max": 0},
 "run_at": "2026-12-02T00:00:00Z"}
```

(The numbers above are placeholders, not results.) `candidates_sha256` is the SHA-256 of the validated candidates written as canonical JSON (sorted keys, no spaces) in unit order. Deterministic fields are all but `measured` and `run_at`. Fields that a status cannot have are `null`: a `refused` record has no `image.entry`, counts, score, bins, `candidates_sha256` or bootstrap, and, when the review record is missing, no `review`; a `timeout`, `limit` or `invalid` record has no counts, score, bins, `candidates_sha256` or bootstrap. The whole record stays private; the public subset is in D-13.

Replay runs offline, on a clone at `scorer_commit` with a clean worktree, from the drive alone (D-4 step 4), so it works after clean-up, in two steps so that the entry never runs beside the private drive (Answer 9, 385b). `replay.py stage RECORD DRIVE_DIR HANDOFF`, as `operator` with the drive mounted, copies only the non-secret files the run used (packed units, `freeze.json`, `set.json`, the entry, its review and both image archives) to the hand-off folder; then the drive is unmounted and unplugged. `replay.py run HANDOFF RESULTS --private-uuid UUID`, as `runner`, refuses before loading any image while the drive is mounted, any container is left or the results folder is not empty, loads both archives (the trusted one checked against `freeze.json`), and reruns every unit through `run.py` with the drive check on, in fresh containers under the frozen limits; `run.py` re-checks every copy against `set.json`. `replay.py score RECORD DRIVE_DIR RESULTS`, as `operator` with the drive plugged in again, runs no container: it recomputes `kit.sha256`, the entry digest, the review digest and `set.sha256`, checks the key against `set.json` and both archives' image ids against the record, re-scores the stored output and compares every deterministic field; any difference fails with the field named. `score.py` alone re-scores saved candidates without a container runtime, for a reader who has the candidates and the key. The public fixture (`tests/fixture/`: a unit generator, a fixed fixture entry, a dummy key and the expected record) replays anywhere with Podman, and its re-score anywhere with Python. Its expected record leaves `scorer_commit`, the image ids, `measured` and `run_at` out: the test binds them at invocation (the current `HEAD` and the images it builds).

### D-10. Fred's runbook (`docs/scorer-runbook.md`)

Each step has a pass condition; any failure in steps 1 to 6 stops the run before private data reaches the machine.

1. **Machine.** The 2012 MacBook Pro with 8 GB of RAM, fresh Omarchy, two local accounts (`operator`, `runner`; only `runner` has container user ids) sharing only the hand-off folder `/srv/sa`, no browser sign-in, no SSH keys, no Git or cloud credentials, no password manager. Pass: listed checks empty (`~/.ssh`, `~/.config/gh`, `~/.git-credentials`, keyrings).
2. **No agent access.** Pass: `command -v claude codex grok agy gemini` finds nothing; `sshd` is disabled; no remote-desktop service runs.
3. **Guest network.** First, from a device on the main network, confirm that a chosen device there answers on a known port and the gateway's admin page answers. Pass: from the scoring machine, internet reachable; both of those connections fail; its address is in the guest range.
4. **Code and trusted image.** Kernel and Podman updated first; versions recorded. Copy the repository by `git bundle` on a USB stick (no credentials on the machine); pass: `HEAD` equals the named commit and the worktree is clean; `prepare.py kit` prints the expected `kit.sha256`. Then build the trusted image once, here, from the pinned `sealed/Containerfile` (base image by digest, packages by hash); record its id, which `freeze.json` carries, and keep its archive for the drive (D-4).
5. **Runtime.** Pass: `podman info` as `runner` shows rootless, cgroup v2 and the `cpu`, `memory` and `pids` controllers; the probe suite (`tests/test_sealed_run.py`) passes on this machine against that image; the drive's UUID is recorded once in `/srv/sa/drive-uuid`, and the drive check refuses with the drive mounted; the figures of task 2.4 (D-14) are recorded.
6. **Review log.** Review model: one line. Each review: entry digest, verdict, reason code, model, version. The review happens on the operator's Mac, with the agent confined to a folder holding only the entry and the public kit, before any run of that entry, calibration included; the record travels with the bundle. Free-text notes and dates stay in the operator's private notes.
7. **Prepare** (D-4) from a commit whose `kit.json` limits are final (a refreeze is merged first), **unmount**, **run** (D-5) as `runner`, check `runner` has no container left, **mount** and **score** (D-7) as `operator`, and save the entry image archive and validated candidates to the drive. All hand-offs go through `/srv/sa`.
8. **Clean up, then replay.** `podman rm -f` by label, remove entry images, clear the hand-off folders. Pass: `podman ps -a` as `runner` and the folders empty. Then **replay** (D-9) in its two steps: stage as `operator`, unplug, re-run as `runner`, plug in, score and compare as `operator`. Pass: replay equal.
9. **Independent replay.** A second operator Fred authorises replays the record offline from the named commit and a copy of the drive, on their own Linux machine with Podman, of the scoring machine's architecture (x86-64), with the code-path check of D-14 passed, in the same two steps with their copy of the drive unplugged during the re-run. Pass: replay equal. This, not Fred's own replay, is the reproduction row 32 waits for.

The full staging records (results, measurements, probe outputs) stay on the drive. The repository's runbook receives only the public subset of D-13 and the pass or fail of each step, through a pull request.

### D-11. Threat model: what an entry could do and what stops it

| Attempt | Stopped by |
| --- | --- |
| Download originals, as pilot 1's hunter did | `--network=none`; reviewed for network use |
| Read the key, seed, originals or other units | Not mounted; private drive unmounted and unplugged whenever an entry runs, replay included, and readable by `operator` only; one unit per container |
| Embed answers | The set is drawn after the freeze from a fresh seed; `entry_bytes` cap; review for data blobs |
| Recognise a date and subtract the original | Originals absent; a 256 KiB entry cannot carry the archive (5,869 days) |
| Tell planted from plant-free units by packing, file times or file order | Both packed and re-encoded alike in memory, written in a shuffled order, one constant time on every file and folder (D-4); telling them apart by pixels would be detection, which is the task |
| Tune its output to the set's make-up | Only "at least as many plant-free units as planted" is published; the split and plants per unit are private (D-4, Answer 8) |
| Write to the host, persist, or poison the scorer | Read-only root and input, no host-writable bind; scorer runs as `operator` from a clean, checked clone |
| Exhaust the machine | CPU, memory, task, wall-time and byte caps; serial units; kill and remove on breach |
| Flood the result or logs | Caps on both streams before parsing; logs not written by the runtime |
| Smuggle a link, pipe or device as its result | `O_NOFOLLOW \| O_NONBLOCK`, regular file with one link, size check on the open descriptor; the host never reads the container's files |
| Keep a child running to tamper with collection | PID 1 kills every other process before collecting; tampering spoils only the entry's own result |
| Run an entry, review or set other than the frozen ones | Gate checks the freeze and `set.json` before building (D-3) |
| Leak hidden data through its output or failure reasons | Output stays private; reasons are fixed codes; only the public subset leaves (D-13, Answer 5) |
| Escape the container | Rootless, no capabilities, no new privileges, seccomp; residual risk bounded by the review, the `runner` account, the unmounted drive and an empty machine on a guest network (Risks) |
| Steer the reviewer by prompt injection | Reviewer confined to a folder of public files; its record holds codes only, its free text stays private; the sandbox holds after approval (decision 206) |

### D-12. Contradictions between sources, and how each ends

- Prompt "planning copies contain reports and prompts only" vs the folders: scripts and detectors exist (Context). Used after the rights check.
- Pilot `score.py` scores a missing output as empty vs the prompt (a failed unit invalidates): the prompt wins (D-6).
- Pilot 2 had no plant-free units vs engine item 4 and decision 123: at least as many plant-free units as planted (D-4, Answer 8).
- Pilot 1 match "at least 5 positions" vs pilot 2 "min(5, length − 1)": pilot 2, as the prompt fixes.
- Engine "current champion as a baseline" vs the pilots' "baseline" (the movers script): Answer 7.
- Engine item 4 "at least as many plant-free units" leaves open "as many as plants or as planted units"; the proof publishes only "at least as many plant-free units as planted units" and keeps the split private (Answer 8); the round size is row 32's.
- Solar is `checking` in `index` and `validateProject` refuses `kit` there: no registry write here; a public solar contest later needs a `contest` project file.

### D-13. What later rows build on

Row 32: the kit layout (`kits/<kit>/`, `MANIFEST`, `prepare.py kit`), the invocation (`run.py` with an entry, its review record and a packed set), `result.v1` and its example, and the public subset, the only part of a record that leaves private storage: `status`, the reason code (no unit name), `kit`, `kit_sha256`, `scorer_commit`, `entry_sha256`, the review's model and version, the image ids, `set_sha256`, `limits`, `units`, `plants`, `recovered`, `candidates`, `set_aside`, `score`, `bins`, the bootstrap conclusion and interval, the `measured` maxima, and whether the independent replay agreed. `candidates_sha256`, entry logs and anything per unit stay private. Row 32 passes to row 34 the runbook, `kit.sha256`, `set.sha256` and that public subset. Row 34's restricted-material check looks for any key, seed, date map, overlay of a hidden set, `heldout-map.json` or unit-level candidates in the public repositories.

### D-14. Fit to the scoring machine (Answer 4)

The scoring machine is a 2012 MacBook Pro with 8 GB of RAM running Omarchy (P84). Its CPU is a 2012 mobile Intel Core i5 or i7 of the Ivy Bridge generation: two cores and four threads in the 13-inch models, four cores and eight threads in the 15-inch [Apple's and Intel's published specifications; the exact model is recorded in task 2.4]. Each figure below not measured on that machine is marked. The last column is measured on the machine itself: in task 2.4, before any limit is set in `kit.json`, or in the calibration of task 8.2, before any limit is frozen. The VM of task 4.1 is arm64 and faster, so its figures fix nothing.

| Item | Check against the machine | Measured on the machine |
| --- | --- | --- |
| Memory per entry | 8 GB installed, a little less usable because the integrated graphics take a share. Omarchy idle with its desktop uses about 1.5 to 2.5 GiB [estimated: a typical Arch Linux Wayland session; not measured]; Podman, `conmon` and `run.py` under 0.2 GiB [estimated]. Provisional `memory` 3 GiB (was 4 GiB). Frozen value: the smallest of twice the incumbent's peak, 3 GiB, and the idle available memory less 1.5 GiB for the host, Podman and the page cache [this proposal's choice]. `/out` (64 MiB) is inside the cap; the container has no swap. If the incumbent's peak plus 1.5 GiB exceeds the idle available memory, the calibration stops and Fred decides. | `MemTotal`; `MemAvailable` in the state the run uses, nothing else open; swap; the incumbent's `memory.peak` per practice day |
| Memory during the draw | The draw holds every packed unit in memory before writing (D-4): about 0.3 GB for 20 units [estimated: 154 KB per frame (187.8 MB ÷ 1,218 frames) × 97 frames × 20], plus one unit's arrays, about 0.2 GB at float64 for 110 frames. Under 1 GiB, with no container running. Row 32's larger rounds check again. | Peak resident memory of `prepare.py draw` (`/usr/bin/time -v`) |
| Cores and the one-process, one-thread rule | `cpus` 1.0 and one thread fit two or four cores and leave at least one core to the host. Host work on the sibling hyper-thread can slow the entry; no CPU pinning is added (it needs the `cpuset` controller, which rootless Podman does not get by default) and the wall-time headroom absorbs it. Runs are on mains power. | Model, cores and threads (`lscpu`); CPU seconds per unit |
| Wall time | One 2012 mobile core is about 3 to 5 times slower than the lead's Mac on single-thread work [estimated: published single-thread benchmark scores of 2012 mobile Ivy Bridge CPUs against a recent Apple-silicon core; the lead's Mac model is not recorded]. Entry A's 58 s mean and 75 s worst whole day [measured on the lead's Mac] become about 3 to 5 and 4 to 6 minutes; entry D's 265 s day would time out. Practice days are 50-frame blocks, so calibration scales the incumbent's seconds per frame to the largest whole day, 110 frames [pilot 2]. The 300 s rule is published and the build does not move it: if that scaled time exceeds 200 s (two thirds of 300 s) [this proposal's choice], the calibration stops and Fred decides. | Wall seconds of the incumbent per practice day |
| Internal disk | Trusted image about 0.4 GB [estimated: slim Debian Python base with NumPy, SciPy and Pillow wheels]; each entry image adds one layer of at most 256 KiB; packed units about 0.3 GB per set. At least 10 GB free is enough [estimated, with headroom]. The 2012 models shipped with a 5,400 rpm disk or flash storage; either reads 0.3 GB per pass without limiting a run. | Free space for `runner` and `operator`; Podman's storage driver |
| Removable drive | Per set: originals and the packed copy about 0.3 GB each; two image archives (`oci-archive` holds every layer) about 0.4 GB each [estimated]; seed, key, freeze and Horizons tables a few MB. About 1.5 GB per set, so any drive of 16 GB or more on a USB 3 port, which every 2012 model has. Formatted ext4, so it has the UUID the mount check uses. | Drive UUID and free space |
| CPU features | Ivy Bridge has SSE4.2, POPCNT and AVX and lacks AVX2, FMA, BMI1, BMI2 and MOVBE: x86-64-v2, not v3 [Intel's specifications]. Nothing relied on needs more: Arch Linux, under Omarchy, and Debian, under the base image, build for baseline x86-64; the NumPy, SciPy (OpenBLAS) and Pillow wheels choose SIMD code at run time above a baseline no higher than x86-64-v2 [the projects' build documentation as the author knows it; not checked on the machine]. Excluded: a base image from a distribution that requires x86-64-v3 (RHEL 10 and its UBI images). gVisor (Answer 4) is not used. | Supported x86-64 levels (`/lib64/ld-linux-x86-64.so.2 --help`); `numpy.show_runtime()` in the trusted image |
| Rootless Podman | User namespaces, cgroup v2, seccomp and rootless overlay storage are kernel features with no CPU requirement, and nothing on the machine uses hardware virtualisation. `memory.peak` needs Linux 5.19 or later and `--log-driver=passthrough` a recent Podman: software that Omarchy's rolling packages supply, not hardware. | Kernel and Podman versions; `podman info` as `runner` (rootless, cgroup v2, `cpu`, `memory` and `pids` delegated, storage driver); `memory.peak` present; the probe suite (runbook step 5) |
| Code paths on a newer CPU | NumPy and OpenBLAS pick code by CPU feature, so a replayer with AVX2 or AVX-512 may round some results differently and write different candidates. Before the draw, the second operator replays the fixture and the incumbent on the practice days; if any candidate byte differs, every container pins the dispatch to the scoring machine's features through NumPy's and OpenBLAS's environment variables, a kit change merged before the draw. | `numpy.show_runtime()` and the OpenBLAS core type, on both machines |
| Scoring and bootstrap | 10,000 resamples of 20 units in pure Python: seconds [estimated]. | — |
| One staging run | Fetch about 70 minutes (network-bound, unchanged); trusted image build 10 to 30 minutes [estimated]; the incumbent on 20 whole days about 1 to 1.6 hours (20 × 58 s × 3 to 5); replay the same; scoring minutes. About 3.5 to 5 hours of machine time [estimated: pilot 2 on another machine, scaled by the factor above], against the 2 hours estimated before. | The whole run, timed in task 8.3 |

## Expected cost (P21)

Nothing runs on Cloudflare and no page changes, so the site's budget is untouched. On the scoring machine, per proof run, all [estimated: pilot 2 measurements on the lead's Mac, scaled to the 2012 machine in D-14; that machine is not yet measured]: 20 whole days of about 97 frames, about 300 MB of originals [968 frames over 10 days, 187.8 MB for 1,218 frames], fetched in about 70 minutes at 75 KB/s [pilot 2, "Full-size frames"]; the incumbent, entry A, in about 1 to 1.6 hours (58 s per day mean, 3 to 5 times slower); replay about the same; about 3.5 to 5 hours in all. The build records the measured per-unit maxima in the record and in `docs/scorer-runbook.md`.

## Risks

- A kernel escape from a rootless container reaches the `runner` account on a machine with no personal data, no credentials and no mounted private drive; a further privilege escalation could read the drive when it is next mounted. Accepted for a private proof; kernel updates before each run are in the runbook.
- The private drive is one copy. Losing it loses replay of that set, not the result record. Fred may keep a second offline copy.
- The overlay's rotation correction was not verified on days with few stars (pilot 2, "Not verified"); a wrong overlay misclassifies a few candidates near planets. Plants keep 15 px from overlay tracks, so a recovery is never set aside by its own plant.
- The scoring machine is about 3 to 5 times slower than the lead's Mac [estimated, D-14]: the incumbent's longest days may pass the published 300 s with headroom, and the calibration then stops for Fred's decision. Calibration on that machine comes before any limit is frozen (Answer 3, task 8.2).
- With 8 GB of RAM, an entry that needs more than the frozen memory cap (at most 3 GiB) fails with `limit`. Accepted for the proof; row 32 publishes the cap.
- A replayer on a newer CPU may get different floating-point results; the check before the draw finds it and pins the code paths (D-14).
- `--log-driver=passthrough`, `--no-hosts` and `memory.peak` depend on the Podman and kernel versions on Omarchy; the build checks both, and the probe suite fails if either is missing.
- 20 units rank nothing; the proof proves the mechanism and replay only. Row 32 sets round size (at least about 150 plants [estimated: pilot 2, "Not verified"]).

## Rollback

Close an unapproved proposal PR. If the proof fails: stop the runner, `podman rm -f` by label, discard scratch and entry images, mark the attempt invalid in the runbook, and keep the private replay inputs on the drive. With no earlier named kit and scorer, scoring stays closed.

## Open Questions for Fred

None open. Fred answered Questions 3 to 8 on 2026-12-02 and the replay question (385) on 2026-12-05; the answers are below.

### Answers (Fred, 2026-12-02; board decisions P78 and P84)

1. **Where does OpenSpec live?** Answered 139a: initialise minimal OpenSpec in `contests`. Done as the first commit of this branch.
2. **Which frozen kit?** Answered 140a: solar M061 for a private proof, once Fred has checked its files and rights. That check is task 2.2, before the build adapts any file.
3. **Which hard ceilings?** Answered 149a, (a): calibrate on safe practice data under the second pilot prompt's serial, single-thread, under-five-minute rule (its slowest whole day took 265 s [measured: the second pilot's report, "Runtimes"]); measure CPU, peak memory, threads and output bytes; freeze finite limits with documented headroom before any untrusted run. Headroom: twice the incumbent's measured maximum on practice data, never above the provisional value; memory also within the machine's budget, and wall time keeps 300 s unless the incumbent cannot meet it there (D-14). The calibration that freezes runs on the scoring machine (task 8.2).
4. **Which runtime?** Answered 149a, (a): rootless Linux containers (Podman) on Omarchy, without gVisor. Fred's words: "just Q4 remember i have an 8GB RAM 2012 macbook pro running Omarchy". The scoring machine is therefore a 2012 MacBook Pro with 8 GB of RAM running Omarchy, and D-14 fits the design to it.
5. **Which output fields?** Answered 149a, (a): the day and numeric candidate fields only; the incumbent is adapted to omit free-text notes; only aggregates of the proof are shared.
6. **What constitutes a bootstrap win?** Answered 149a, (a): the lower bound of the two-sided 95% paired score-difference interval exceeds zero [pilot 2 rule: the second pilot's report, "Pairwise"]; method, resample count and public seed frozen (D-8).
7. **Which detector is the kit's incumbent?** Answered 149a, (a): entry A (Codex Sol, pilot 1), +20.4 in pilot 2, with its `note` field and debug file removed.
8. **What is published about the hidden set's make-up?** Answered 149a, (a): only the rule that at least as many units are plant-free as planted; the operator picks the planted share and the range of plants per planted unit at each draw, and both live only in the key.

### Answers (Fred, 2026-12-05; board decision P271)

9. **How does replay re-run the entry?** Answered 385b: in two steps. The frozen entry re-runs as `runner` with the private drive unplugged, on a copy of the non-secret files only, with the drive check on; then the operator plugs the drive in and a second step only scores and compares the stored output (D-9). The build had re-run the entry as `operator` with the drive mounted and its check switched off by an all-zero UUID; that path is gone, and `operator` has no container user ids.

## Cross-review

One round on 2026-12-02, both reviewers given the same read-only prompt and a copy of the change with its sources outside any repository. **Astra high** (`gpt-6.2-astra`; reviewer B): "reject", 19 findings. **Gemini Neon high** (`gemini-4-neon-high`, `agy-run`): not run; it was unavailable from its first turn, and no second round with it is held (P75 makes Gemini optional; Astra is the mandatory reviewer, P14).

| # | Finding (Astra) | Decision | Reason and change |
| --- | --- | --- | --- |
| 1 | The launcher checks the review against the bytes but not against the set's freeze | Accepted | Gate also refuses `not_frozen` (entry, review, kit, image, scorer, packed files against `freeze.json` and `set.json`); image built from the checked copy (D-3, spec) |
| 2 | A detector that reports its folder name returns `in`, not `uNN` | Accepted | Unit mounted and passed as `/in/<unit>` (D-5, spec). Entry A does exactly this |
| 3 | The collector shares the entry's user and runs while children may still write | Accepted in part | PID 1 kills every other process before collecting (D-5). A separate channel is not added: what an entry can forge is only its own result |
| 4 | Opening a named pipe blocks; hard links not checked | Accepted | `O_NONBLOCK`, one link, checks on the open descriptor; pipe and hard link in the scenario (D-5, spec) |
| 5 | Podman's `--read-only` still adds writable `/tmp`, `/var/tmp`, `/run`; "only two mounts" is false | Accepted | `--read-only-tmpfs=false`, `--ipc=none`; scenario now tests writes to those paths and says "only bind" and "only writable mount" (D-5, spec) |
| 6 | Checking one mount point misses the drive mounted elsewhere; a leftover container survives | Accepted | Refusal by the drive's UUID anywhere, and when `runner` has any container; runbook checks before mounting (D-4, D-5, D-10) |
| 7 | Clean-up deletes the only packed copy; the entry image is never archived | Accepted | Drive keeps packed units, freeze, entries, reviews and both image archives; replay reads the drive alone after clean-up (D-4, D-9) |
| 8 | Rescoring pilot outputs needs the pilot key; `score.py` writes beside it | Accepted | Both rescoring steps cut; pilot scripts verified on synthetic units with dummy truth (tasks 3.1, 5.2) |
| 9 | Calibration runs the incumbent before its review; a refreeze after merge leaves the kit off the named commit | Accepted | Review before calibration; a refreeze is merged before the draw (tasks 4.4, 7.1, 8.2, 8.3; D-10) |
| 10 | "Finite" admits zero and negative limits; delegation does not prove effective limits | Accepted | Positive ranges with upper bounds for CPU and wall time; create, read back effective limits with `podman inspect`, then start (D-5, spec) |
| 11 | Deterministic fields and failure reasons may carry entrant text out | Accepted | Reasons are fixed codes with schema paths, never entrant text; the whole record is private; D-13 names the public subset, without `candidates_sha256` or anything per unit |
| 12 | Fred's own replay is not the independent reproduction the prompt requires | Accepted | Runbook step 9 and task 8.4: a second authorised operator replays offline; row 32 waits on it |
| 13 | Refused records cannot carry image ids, counts or a missing review | Accepted | Nullable fields by status (D-9, spec) |
| 14 | A committed fixture cannot hold its own commit or image ids | Accepted | The fixture's expected record omits them; the test binds them at invocation (D-9, spec) |
| 15 | Nearest rank at 2.5% of 10,000 is index 249, not 250 | Accepted | `ceil(p × B) − 1`: d[249], d[9749]; 6b d[999]; scenario checks index 249 and a `replaces` case (D-8, spec) |
| 16 | The draw scenario does not check equal controls or identical packing | Accepted in part | Scenario adds half planted, same settings, every packed file listed; packed-file integrity is checked by the gate (finding 1), not a separate test |
| 17 | A closed port on a flat network passes the isolation check | Accepted | A device's port and the gateway's admin page on the main network are first confirmed open from that network (D-10 step 3) |
| 18 | Staging evidence lands in the repository with no separate destination | Accepted in part | Full records stay on the drive; the runbook gets only the public subset and pass or fail, by pull request. Invariant 3 is about shared databases, buckets and repositories between staging and production; no production exists here |
| 19 | The 15-pixel separation in `plants.py` applies to first positions only | Accepted | Context now says so and the published rule is kept as written; the new known-object rule applies in every shared frame (Context, D-4) |

Rejected: none outright; the parts not taken in 3, 16 and 18 are explained above.

### Second review

The integrator's reviewer read the revised change on 2026-12-02 ("fix first", 12 findings). Each fix below is applied; finding 12 asked for none.

| # | Finding | Fix | Where |
| --- | --- | --- | --- |
| 1 | Two absolute local paths with a user name in Open Questions 3 and 6 | Each source now named by description ("the second pilot's report"), no path; the tree carries no local path, user name, machine name, account or email. History is not rewritten here: the owner decides it at the launch rehearsal | Open Questions 3, 6 |
| 2 | File times and write order could show which units were planted | Units planted and encoded in memory, written in one shuffled pass, then every packed file and folder set to one constant access and modification time in a fresh shuffled order; the read probe asserts equal times | D-4 step 3, D-11, spec (preparation, read scenario) |
| 3 | The reviewer's free-text reason could carry local files into the public repository | Reviewer confined to the entry folder by its sandbox or allowed-paths setting; `review.json` holds codes only (`reason_code` from a fixed list); free text and dates stay private | D-3, D-10 step 6, D-11, spec (review gate), tasks 7.1 |
| 4 | Podman still binds `/etc/hosts`, `/etc/hostname`, `/etc/resolv.conf`, `/run/.containerenv` | `--no-hosts --dns=none`; assertion now "the only bind of host data is the unit; runtime files are not writable by 65534"; the four paths added to the write probe | D-5, Risks, spec (sealed run, write and read scenarios) |
| 5 | The trusted image's origin and the reference its id matches were unstated | Built once on the scoring machine from the pinned `Containerfile` in runbook step 4 (now Code and trusted image, before Runtime); id recorded in `freeze.json`, archive to the drive; the "matches" check dropped; the independent replayer uses the same architecture | D-3, D-10 steps 4, 5, 9, tasks 8.1 |
| 6 | No document named where phase 4 goes green | Build host: a Podman machine VM on the operator's Mac (rootless, cgroup v2); the scoring machine stays agent-free and confirms the probes in runbook step 5 | tasks 4.1 |
| 7 | Public kit and tasks gave the set's make-up (half plant-free, exactly 4 plants) | Open Question 8 added; under its default (a) only "at least as many plant-free units as planted" is public, the split and plants per unit are private arguments of the draw | Context, D-2, D-4, D-11, D-12, Open Question 8, proposal, spec, tasks 8.3 |
| 8 | The owner's manual steps and time per run were not listed | One bullet: steps per entry and per set, about 2 h of machine time for 20 days, inherited by row 32 every round | proposal, "What Fred should know" |
| 9 | Owner details: home network layout, spare laptop model, local account name, reviewer account, quota text | Written as "the operator", "the scoring machine", `operator`, "reviewer B", "the main network"; quota text removed | proposal, D-5, D-10, D-11, Risks, Cross-review, tasks |
| 10 | Spec omitted Horizons tables from the private list; the private-mount check ran once per call | Horizons tables added; the UUID and container check repeats before each `podman create` | D-5, spec (preparation, sealed run) |
| 11 | Counts and wording: seven probes, replay re-score split across files, ambiguous score sentence, Q4(b) not an option | Six probes (17 tests hold); the replay scenario stays one test in `test_sealed_run.py`; R − λ × (C ÷ U) in the spec; Q4(b) is gVisor | tasks preamble, spec (score), Open Question 4 |
| 12 | Threat-model controls that hold | None needed | — |
