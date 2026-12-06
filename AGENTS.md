# Working on the Still Alone contests

## Golden rules

- Every commit carries a `Signed-off-by:` line from the responsible person. The operator signs for work written by an agent.
- Keep secrets out of the repository, commit messages and logs.
- @fredestante approves every proposal and personally merges changes to `main`.
- Every change to `main` goes through a pull request. Never force-push to `main`.
- Follow these merge rules while private. GitHub's free plan may not enforce them on private repositories. Enable the rules in settings when the repository becomes public.

## Where things live

Keep the published rules, scoring code and entrant data together for each round. Identify the code version used to produce its results. Keep the contest hold-out data in private storage.

- `kits/<kit>/`: one frozen kit. `MANIFEST` lists the SHA-256 of every release file; `kit.sha256` is the SHA-256 of `MANIFEST`. Regenerate it with `python scorer/prepare.py manifest kits/<kit>` after any change to a kit file.
- `sealed/`: the trusted image (`Containerfile`, hashed `requirements.lock`), the launcher `run.py` and the in-container collector `entry.py`.
- `scorer/`: private preparation (`prepare.py`), validation, scoring, replay and the calibration of task 8.2 (`calibrate.py`). `validate.py`, `score.py`, `replay.py` and `calibrate.py` use the standard library only.
- `tests/`: synthetic units, dummy keys, probe entries and fakes only.
- `docs/scorer-runbook.md`: the owner's steps on the scoring machine.
- `tools/public.py`: the only writer of public round, entry and batch records (schemas, the D-13 projection, phase transitions, standings and champion). `tools/rounds.py`: the operator's round commands. Both use the standard library only; tests in `tests/test_rounds.py` (`python3 -m unittest tests.test_rounds`).
- `rounds/<project>/`: each contest's public round files, entry files and delivery records, changed only by pull requests the tools open and Fred merges. `rounds/project-accounts.json`: the GitHub user ids of the project's own accounts.
- `docs/round-runbook.md`: the operator's steps for each round, from announcing round 1 to a correction.
- Entry pull requests add one `entries/<kit>/detect.py` and are never merged or closed; `CONTRIBUTING.md` and the pull request template say so.
- Private, never in a repository: hidden sets, keys, seeds, originals, date maps, overlays of a hidden set, result records and per-unit candidates. They live on the private drive.

Record accepted decisions in `docs/decisions.md`. Use `LICENSE-CONTENT.md` for attribution.

## Invariants

- Hidden test pages and contest hold-out data are in no repository. Name a test set only by its fingerprint.
- No secret in the repository.
- Staging and production never share a database, a bucket or a repository.

## Voice of the copy

Use dry, exact British English. State the scoring rule and units.

## Run and verify

From the repository root, compare the instruction files and check the patch for whitespace errors.

```sh
cmp CLAUDE.md AGENTS.md
git -C "$PWD" diff --check
```

Run the tests with Python 3.12 or later and the packages of `sealed/requirements.lock` installed with `--require-hashes`:

```sh
python -m unittest discover -s tests -t .
```

Commit first: preparation and the launcher refuse a clone whose tracked files differ from `HEAD`, so a test run on uncommitted changes reports `not_frozen` or `scorer_modified`.

The six sandbox probe tests and the fixture's container replay need rootless Podman with cgroup v2. Without it they report "not run", and the sandbox is not verified.

## Workflow of a change

Propose the change and obtain approval from @fredestante before implementation. Submit the smallest change on a branch, signed off, with verification steps in the pull request. Update the affected guidance and record accepted decisions.

## State

Private. Nothing has been published. The contest scorer of row 31 (`add-contest-scorer`) is built; it was calibrated on the scoring machine (task 8.2) and its limits are frozen in `kits/solar-m061/kit.json`. The round tools of row 32 (`add-contest-rounds`) are built; no round file exists yet, and the first public kit (`add-radio-pulses-kit`) is not built.
