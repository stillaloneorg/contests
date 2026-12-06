# Still Alone · contests

This repository is for the detector contests at stillalone.org. It is the home for contest rules, kits, scoring code and data released to entrants.

The repository is private and being set up. Nothing has been published. It holds the contest scorer of row 31: one frozen kit (`kits/solar-m061/`), the sealed container run (`sealed/`), private preparation, validation, scoring and replay (`scorer/`), and the owner's runbook (`docs/scorer-runbook.md`).

## Run and check locally

From the repository root, check that the instruction files match and that the patch passes Git’s whitespace check, then run the tests with Python 3.12 or later and the packages of `sealed/requirements.lock`. The sandbox probe tests need rootless Podman with cgroup v2 and otherwise report "not run".

```sh
cmp CLAUDE.md AGENTS.md
git -C "$PWD" diff --check
python -m venv .venv
.venv/bin/pip install --require-hashes --only-binary=:all: -r sealed/requirements.lock
.venv/bin/python -m unittest discover -s tests -t .
```

Commit before running the tests: preparation and the launcher refuse a clone whose tracked files differ from `HEAD`.

Run the round tools' tests with `python3 -m unittest tests.test_rounds` (standard library only). `docs/round-runbook.md` gives the operator's commands for each round.

## Deploy

This repository has no deployment. Only `stillaloneorg/site` deploys.

## Where to change what

Keep the published rules, scoring code and entrant data together for each round. Identify the code version used to produce its results. Keep the contest hold-out data in private storage.

For changes to the skeleton, edit contribution rules in `CONTRIBUTING.md`, agent instructions in both `CLAUDE.md` and `AGENTS.md`, and decision records in `docs/decisions.md`. The content terms and attribution form are in `LICENSE-CONTENT.md`.
