# Still Alone · contests

This repository is for the detector contests at stillalone.org. It is the home for contest rules, kits, scoring code and data released to entrants.

The repository is private and being set up. Nothing has been published. It contains only the repository skeleton.

## Run and check locally

There is no application to run or test suite to install. From the repository root, check that the instruction files match and that the patch passes Git’s whitespace check.

```sh
cmp CLAUDE.md AGENTS.md
git -C "$PWD" diff --check
```

## Deploy

This repository has no deployment. Only `stillaloneorg/site` deploys.

## Where to change what

Keep the published rules, scoring code and entrant data together for each round. Identify the code version used to produce its results. Keep the contest hold-out data in private storage.

For changes to the skeleton, edit contribution rules in `CONTRIBUTING.md`, agent instructions in both `CLAUDE.md` and `AGENTS.md`, and decision records in `docs/decisions.md`. The content terms and attribution form are in `LICENSE-CONTENT.md`.
