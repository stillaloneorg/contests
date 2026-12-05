# Still Alone contests

## Stack

Python 3.12 or later. Kits, `sealed/entry.py` and `scorer/prepare.py` use NumPy 2.3.5, SciPy 1.16.3 and Pillow 12.0.0
from `sealed/requirements.lock` (installed with `--require-hashes`); `scorer/validate.py`, `score.py`, `replay.py` and
`sealed/run.py` use the standard library only. Entries run in rootless Podman containers built from `sealed/Containerfile`
(`python:3.12-slim` pinned by digest). Tests: `python -m unittest discover -s tests -t .`.
Nothing in this repository deploys.

## Invariants

1. Hidden test pages and contest hold-out data are in no repository. A test set is named only by its fingerprint.
2. No secret in the repository.
3. Staging and production never share a database, a bucket or a repository.

## Change conventions

- Start each kebab-case change ID with a verb.
- Open the proposal on `feat/<change-id>--proposal`. Run `openspec validate <id> --strict` and resolve every validation error.
- Fred (@fredestante) must approve the proposal before implementation begins on `feat/<change-id>`.
- Sign off every commit. The responsible person signs for agent-written work.
