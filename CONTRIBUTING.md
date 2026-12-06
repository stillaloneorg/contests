# Contributing

Submit every change through a pull request.

Sign off every commit with `git commit -s`. The `Signed-off-by:` line records the responsible person’s certification under the [Developer Certificate of Origin](https://developercertificate.org/). For work written by an agent, the person running the agent signs off. There is no contributor licence agreement.

## Contest entries

A contest entry is a pull request that adds one file, `entries/<kit>/detect.py`, for a kit whose contest takes entries. The contest page on stillalone.org (linked from Work) gives the kit, its rules and the "Enter on GitHub" button, which opens GitHub's new-file page at the right place.

- Change only that file. A pull request that changes any other file is not an entry.
- Sign off the commit in your own name. The person who signs off is the entrant.
- The program follows the kit's `RULES.md`: no data, no network access, no installs and no other files.
- To change the program, update the same file in the same pull request. Each new revision is reviewed again.
- Entry pull requests are never merged and never closed by the maintainers. Review, practice scores and weekly results appear on the contest page, not in the pull request.
- Submit well before the close. A revision counts from the time the site first sees it, and the close is a fixed UTC time.
