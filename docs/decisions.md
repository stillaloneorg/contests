# Decision log

Add one entry for each decision accepted for this repository. Give the reason and link to the discussion or pull request so a reader can trace the decision to its source.

| Number | Date | Decision | Why | Who decided | Where it was decided |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-02 | OpenSpec lives in this repository. | Row 31's proposal needed a home before any code existed. | Fred (139a) | Board decision P78 |
| 2 | 2026-12-02 | The first frozen kit is solar M061, for a private proof. | The two solar pilots supplied a tested plant distribution, scorer and incumbent. | Fred (140a) | Board decision P78 |
| 3 | 2026-12-02 | Hard limits are calibrated on practice data under the serial, single-thread, five-minute rule, with headroom of twice the incumbent's maximum, never above the provisional values, frozen before any untrusted run. | Limits must be measured, not guessed, on the machine that scores. | Fred (149a, Question 3) | `openspec/changes/add-contest-scorer/design.md`, Answers; P84 |
| 4 | 2026-12-02 | Entries run in rootless Podman containers on Omarchy, without gVisor, on the 2012 MacBook Pro with 8 GB of RAM. | The scoring machine is Fred's 2012 MacBook Pro running Omarchy. | Fred (149a, Question 4) | design.md, Answers and D-14; P84 |
| 5 | 2026-12-02 | An entry's output holds the day and numeric candidate fields only; the incumbent drops its free-text note; only aggregates of the proof are shared. | Free text could carry hidden data out. | Fred (149a, Question 5) | design.md, Answers |
| 6 | 2026-12-02 | A challenger wins only when the lower bound of the two-sided 95% paired bootstrap interval is above zero: 10,000 resamples, seed 31, nearest rank. | The second pilot's ranking rule, made exact and reproducible. | Fred (149a, Question 6) | design.md, Answers and D-8 |
| 7 | 2026-12-02 | The incumbent is entry A (Codex Sol, pilot 1), +20.4 in pilot 2. | Best score of both pilots. | Fred (149a, Question 7) | design.md, Answers |
| 8 | 2026-12-02 | Only "at least as many units plant-free as planted" is published about a hidden set; the planted share and plants per unit are chosen privately at each draw. | An entry must not tune its output to the set's make-up. | Fred (149a, Question 8) | design.md, Answers and D-4 |
| 9 | 2026-12-04 | Every M061 file named in task 2.2 may be published: Apache 2.0 for code, CC BY 4.0 for the practice manifest. The pilot keys and seeds are never copied. | Rights check before adaptation. | Fred (343a) | Board decision P241 |
| 10 | 2026-12-04 | The scorer layout, kit fingerprint, entry contract, review gate, private preparation, sealed run, validation, score, record and replay are built as design D-1 to D-14. | Approved proposal of row 31. | Fred (149a, 150a) | `stillaloneorg/contests` PR 1; P84, P85 |
| 11 | 2026-12-04 | The set's `freeze.json` and `set.json` are also copied to the runner's folder. | The launcher's freeze gate must read them while the private drive is unmounted; both hold digests only. | Conductor of the build (fix to D-4 step 4) | This build's pull request |
| 12 | 2026-12-04 | The provisional limits stay as designed (1 CPU, 300 s, 32 tasks, 3 GiB, 64 MiB scratch, 1 MiB result, 1 MiB log, 256 KiB entry). | Task 2.4 measured 7.6 GB of RAM with about 5.6 GB available and 4 threads: 5.6 GB less 1.5 GB is above 3 GiB, and one CPU leaves at least one core to the host. Frozen only after task 8.2. | Conductor, by the rules of D-14 | Board decision P258; this build's pull request |
