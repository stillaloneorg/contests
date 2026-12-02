# Still Alone contests

## Stack

None yet. The repository holds contest rules, kits, scoring code and the data released to entrants.
The first change that adds code names its language, versions and test runner here.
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
