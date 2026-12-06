# Round runbook

The operator's steps for a detector contest (row 32, `add-contest-rounds`). Each step names the machine it runs on and a pass condition. The operator's Mac has Fred's GitHub login (`gh`) and opens the pull requests Fred merges. The scoring machine has no credentials and no network during a run. Only the D-13 projections travel from the scoring machine to the Mac, on the USB stick. Row 31's `docs/scorer-runbook.md` covers the scoring machine itself.

Every command below runs from the root of a clean `contests` checkout. Every record-changing command opens one signed-off pull request; nothing changes until Fred merges it, and the site mirrors only merged records. A refusal prints `refused: <code>` and writes nothing.

## Before the first round

1. The registry project of kind `contest` is `open`, and its `kit.sha256` equals the SHA-256 of `kits/<kit>/MANIFEST`.
2. The kit is a public kit: its `kit.json` has `summary`, `match_rule_text`, `bin_labels`, `limit_labels` and `round_units`, and it ships its practice loader and injection tool. The first is `add-radio-pulses-kit`.
3. The Records table of `docs/scorer-runbook.md` has a row for this kit whose Replay and Independent replay are `agreed`. The tool pins the scorer commit of the last such row, which must be one of `main`'s own first-parent commits; `main`'s later commits (the row itself among them) do not need a replay.
4. `rounds/project-accounts.json` lists the GitHub user ids of the project's own accounts (Fred adds them by pull request).

Pass: all four hold. `open` refuses without 1 and 3.

## Announce round 1 (practice, no date)

On the Mac:

```sh
python3 tools/rounds.py announce <project>
```

Fred merges the pull request. Pass: within a few minutes the contest page shows "Practice open", "Round 1", "Coming in a few days" and "Enter on GitHub", and no date. Entries are received and get practice scores. Nothing opens round 1 by a timer.

## Open a round

Fred chooses when round 1 opens. Each later round opens after the previous round is scored or empty. On the Mac:

```sh
python3 tools/rounds.py open <project>
```

The tool sets the close to the first Sunday 23:59 UTC at least seven days ahead and pins the kit, scorer commit and incumbent. No option sets another close, so merge the pull request the same day. Pass: the page shows "Open for entries" and "Closes {date and time} UTC".

## Per entry: review and practice

1. On the Mac, run row 31's review agent on the entry's head `detect.py` with the public kit, as `docs/scorer-runbook.md` says. It writes a `review.json`.
2. Record the review. Add `--start-practice` when practice starts at once:

   ```sh
   python3 tools/rounds.py review <project> <pr> <review.json> --start-practice
   ```

   The tool fetches the pull request's head `detect.py` and refuses unless its SHA-256 equals the review's `entry_sha256`. Pass: after the merge, the entry row shows "Practice running" (or "Practice queued" without the flag, "Review refused" with its reason for a refused review).
3. Copy the entry, its `review.json` and the kit to the USB stick. On the scoring machine, prepare the practice units with the kit's practice loader and injection tool at the round file's public `practice_seed`, then:

   ```sh
   python3 tools/rounds.py practice --kit <kit dir> --entry <detect.py> --review <review.json> --units <units dir> --set <new set dir> --out <result.json> --trusted-image <image> --private-uuid <uuid> --run-id <id> --key <public key>
   python3 tools/rounds.py project <result.json> <projection.json>
   ```

   Pass: `project` writes the projection; only it goes back on the stick.
4. On the Mac, record the practice result from the projection:

   ```sh
   python3 tools/rounds.py review <project> <pr> <review.json> --practice-result <projection.json>
   ```

   It refuses unless the revision already has an approved review and the projection carries the same `entry_sha256` and kit. Pass: after the merge, the row shows "Practice score {score}", or a "No score" state with its reason.

A changed head needs a new review: the row shows "Revision changed" until step 2 runs again for the new revision.

## Per week: freeze, score, publish

1. After the close, on the Mac, read the receipts from the site's database (in the site repository):

   ```sh
   node scripts/contest-receipts.ts production <project> <round> > receipts.json
   ```

   It refuses unless a complete pull request read started at or after the close. Pass: the file is written.
2. Freeze, in `contests`:

   ```sh
   python3 tools/rounds.py freeze <project> <round> receipts.json
   ```

   Pass: after the merge, the page shows "Closed to entries", "Preparing the round" and "Entries admitted". With no admitted entry the round becomes `empty` and the page shows "Closed with no entries" or "No entries qualified for this round."; skip to the next round.
3. Mark scoring and run it on the scoring machine as row 31's runbook says (freeze, draw `round_units` units, run every admitted entry, the incumbent and the kit incumbent on one fresh set, score with the incumbent as champion, Fred's replay):

   ```sh
   python3 tools/rounds.py phase <project> <round> scoring
   ```

   Run each result's replay `score` step with `--out <dir>/replay-<name>.json` (row 31's runbook, step 8); on `equal` it writes the agreed outcome bound to that record's digest. Then project each private result with its outcome into a projections folder (`<pr>.json`, `incumbent.json`, `kit.json`) and carry only that folder on the stick:

   ```sh
   python3 tools/rounds.py project <record.json> <projections dir>/<name>.json --replay <dir>/replay-<name>.json
   ```

   Without `--replay` the projection says `pending`, and an outcome for another record is refused. The clone needs the pinned kit: a result whose `kits/<kit>/MANIFEST` is missing or has another digest is refused with `kit_identity`. Pass: every admitted entry has a projection and each says `agreed`.
4. Publish on the Mac:

   ```sh
   python3 tools/rounds.py publish <project> <round> <projections dir>
   ```

   The tool refuses a pending or disagreeing replay and computes the standings and champion itself. Pass: after the merge, the page shows "Round scored" and the standings.

## Pause and resume

- Stop intake: Fred sets the registry project to `paused` by an `index` pull request. The page shows "Intake paused".
- Stop scoring: `python3 tools/rounds.py phase <project> <round> paused`. The page shows "Scoring paused".
- Resume: `python3 tools/rounds.py phase <project> <round> resume` writes the exact phase the round left (`preparing` or `scoring`).

Pass: frozen evidence, pull requests and pending batches are unchanged by a pause.

## Correction

A wrong publication is corrected by a new commit of the round file, never by rewriting history:

```sh
python3 tools/rounds.py correct <project> <round> <projections dir> --accepted <commit>
```

`<commit>` is the commit in the contest page's "Published result" or "Corrected result" link: the version the site last accepted. The correction is built on that version, so a correction the site refused is replaced, never built on. Only the results, the incumbent and kit results and the standings change; `earlier` gains the replaced commit. The close, receipts, set and kit never change, and a champion change affects only the next round opened. Pass: the page shows "Corrected result" with a link to the earlier publication.

## Real-data batch (candidates for checking)

On the scoring machine, with the champion's program:

```sh
python3 tools/rounds.py realrun --kit <kit dir> --entry <detect.py> --review <review.json> --units <units dir> --set <new set dir> --out <summary.json> --trusted-image <image> --private-uuid <uuid> --run-id <id> --batch <n> --program <program record>
```

Carry only `summary.json` (counts) on the stick, then on the Mac:

```sh
python3 tools/rounds.py batch <project> summary.json
```

Pass: the page's candidates section shows the batch. Until row 30's checking intake exists it reads "Waiting for the checking queue."; the candidates themselves stay on the private drive.

## Gap recovery

If the site's `contests` job fails with `contest_gap`, more than 250 first-parent commits of `main` separate its cursor from the head. From the site repository, Fred moves the cursor to a commit within 250 of the head (owner step, production database):

```sh
npx wrangler d1 execute DB --env production --remote --command "UPDATE contest_cursor SET \"commit\" = '<sha>' WHERE id = 1"
```

Records changed only in the skipped commits are not imported. List them with `git log --first-parent --name-only <old cursor>..<sha> -- rounds/`, and re-propose each one by its tool (for a round already published, `correct` with the same projections and the page's result commit). Pass: the next minute's job succeeds and the page shows the current records.

## Known limits

Each is rare and recoverable; none is guarded further.

- The tool no longer finds the commit that last changed a round file by walking compares (review 2, item 2): `correct` takes it from the page's result link (`--accepted`).
- `project` hashes the result file and then reads it again to project it (item 4): a file replaced between the two reads could pair one result's agreement with another's output. Run it on a file nothing else is writing.
- The registry reader accepts a YAML subset (item 8): a registry-valid project file in another form, such as a folded title, makes `announce` and `open` refuse. Rewrite that field in plain form by an `index` pull request.
- The first-parent check walks at most 1,000 commits of `main` (item 9): an older scorer commit, or an older `--accepted` commit, is refused with `scorer_commit`. Replay a newer scorer commit and record it in Records; correct from a newer accepted publication.
