## ADDED Requirements

### Requirement: Frozen kit and its fingerprint
A contest kit SHALL be one folder under `kits/` whose release files are listed in `MANIFEST`, one line `<sha256>  <path>` per file, sorted by path, `MANIFEST` excluded. The kit fingerprint `kit.sha256` SHALL be the SHA-256 of the bytes of `MANIFEST`, written as 64 lowercase hex characters. The fingerprint command SHALL refuse a kit in which a listed file is missing or differs from its digest, or a file is present but not listed. `kit.json` SHALL freeze the unit format, the match rule, λ, the overlay rule, the bins, the rule that at least as many units are plant-free as planted, the bootstrap method and the limits. No hidden set, key, seed, date map, planted share or plants-per-unit count SHALL be part of a kit.

#### Scenario: The kit fingerprint changes when a release file changes
- **GIVEN** a fixture kit with a valid `MANIFEST`
- **WHEN** one byte of a release file changes and `MANIFEST` is regenerated
- **THEN** the printed `kit.sha256` differs from the previous one and both are 64 lowercase hex characters
- **AND** the fingerprint command refuses the kit when the file changes without regenerating `MANIFEST`, or when an unlisted file is added

### Requirement: Entries run only after an approved review of the same bytes
An entry SHALL be one source file `detect.py` of at most `limits.entry_bytes`, run as `python detect.py DAYDIR OUT.json` in a one-layer image built from the trusted image with no network and no pull. A review record SHALL hold only the entry digest, the verdict, a reason code from a fixed list, the model, its version and the checklist digest. Before building or starting anything, the launcher SHALL require a review record whose verdict is `approved`, which names a model and a model version, and whose `entry_sha256` equals the SHA-256 of the entry's bytes; otherwise it SHALL write a result with status `refused` and reason `not_approved` or `changed_after_review` and start no container. It SHALL also refuse, with reason `not_frozen`, when the set's freeze record does not list the entry's digest and the review record's digest, when the kit fingerprint, trusted image id or scorer commit present differ from the freeze, or when a packed file differs from the set's manifest. The image SHALL be built from the checked bytes.

#### Scenario: A refused entry and an entry changed after review never start
- **GIVEN** an entry whose review record says `refused`, and a second entry approved and then changed by one byte
- **WHEN** the launcher is called for each
- **THEN** each result has status `refused`, with reasons `not_approved` and `changed_after_review`, and no score
- **AND** an approved entry that the set's freeze record does not list is refused with reason `not_frozen`
- **AND** no image was built and no container with the run's label was created

### Requirement: Private preparation after the freeze
Preparation SHALL refuse to draw a hidden set unless a freeze record names `kit.sha256`, the SHA-256 of each entry to be scored, the digest of each approved review record, the trusted image id and the scorer commit, and every named digest matches the files present. The draw SHALL use a fresh seed from a cryptographic source, never printed; SHALL leave at least as many units plant-free as planted, taking the planted share and the range of plants per planted unit as private arguments recorded only in the key; SHALL pack every unit alike (label blanked, frames renamed, every frame re-encoded with identical settings, relative times only, every file written in one shuffled pass after all units are prepared, one constant access and modification time on every packed file and folder); and SHALL write originals, seed, key, date map, Horizons tables and overlay only to the private store, and the packed units only to the runner's folder. The set fingerprint `set.sha256` SHALL cover every packed file, the key and the freeze record.

#### Scenario: Hidden-set preparation requires frozen entry and kit digests
- **GIVEN** a fixture kit, an approved fixture entry and dummy originals
- **WHEN** preparation is asked to draw with no freeze record, and again with a freeze record whose entry digest no longer matches the entry
- **THEN** both are refused, and no seed, key or packed unit is written
- **AND** with a matching freeze record the draw writes the key and seed only to the private store, given a planted share and a plant range, leaves at least half the units plant-free, gives each planted unit a plant count within that range, re-encodes planted and plant-free units with the same settings, gives every packed file and folder the same modification time, and `set.json` lists every packed file and the freeze record's digest

### Requirement: Sealed container run
The launcher SHALL run one container per unit, one at a time, as the dedicated runner account under rootless Podman, with no network and no Podman-written hosts or DNS file, a read-only root with no runtime-added writable mounts and no shared-memory mount, a non-root user, every capability dropped, no privilege escalation, the unit bound read-only at `/in/<unit>` and passed as the day folder, an in-memory output scratch of `limits.scratch_bytes` at `/out`, and caps on CPU, memory without swap, tasks and wall time; it SHALL bind no other host data, the runtime files Podman still provides SHALL not be writable by the entry's user, and no other path SHALL be writable. It SHALL refuse to start, with reason `limit_unavailable`, when any limit is missing, not a number or outside its allowed range, or when the cpu, memory or pids controller is unavailable to the runner; with reason `private_mounted`, when a filesystem with the private store's identifier is mounted anywhere or the runner account has any container, checked again before each unit's container is created; and it SHALL start a created container only after reading back effective CPU, memory, swap and task limits equal to the kit's. On a breach it SHALL kill the whole container and discard the unit's output. After every unit it SHALL remove the container and confirm that none with the run's label remains. The first failing unit SHALL end the entry's run with status `timeout`, `limit` or `invalid`, a reason naming the unit, and no score.

#### Scenario: The launcher refuses to start when a limit is unavailable or private storage is mounted
- **GIVEN** an approved fixture entry
- **WHEN** the launcher is called with a `kit.json` whose memory limit is null, again with a task limit of zero, and again with a filesystem carrying the private store's identifier mounted at another path
- **THEN** the first two calls end with reason `limit_unavailable`, the third with `private_mounted`, and no container is created

#### Scenario: An approved test entry cannot reach the network
- **GIVEN** a TCP listener on a local test peer, which a control container with networking reaches by IP address
- **WHEN** an approved probe entry connects to the same address and port, and resolves a public host name
- **THEN** the connection fails because no route exists, the lookup fails, and the probe reports both failures in its result
- **AND** the listener records no connection

#### Scenario: The input mount and paths outside disposable scratch reject writes
- **WHEN** an approved probe entry tries to create, modify or delete a file in its unit folder, `/`, `/etc`, `/sealed`, `/entry`, `/tmp`, `/var/tmp`, `/run`, `/dev/shm`, `/etc/hosts`, `/etc/hostname`, `/etc/resolv.conf` and `/run/.containerenv`, and writes a file in `/out`
- **THEN** every write outside `/out` fails and the write in `/out` succeeds
- **AND** after teardown the unit's files on the host have their original digests

#### Scenario: The entry cannot read the dummy key or the original unit
- **GIVEN** a dummy key and an original unit on the host at known paths, and the runner's home
- **WHEN** an approved probe entry tries to open those paths and lists every mount it can see
- **THEN** every open fails, the only bind of host data is the unit, read-only, and the only writable mount is `/out`
- **AND** every file and folder under its unit has the same modification time

#### Scenario: The process ceiling stops excess children and teardown leaves none running
- **WHEN** an approved probe entry starts processes and threads until creation fails, then leaves them running and exits
- **THEN** no more tasks than `limits.tasks` existed at once
- **AND** after teardown no process of the run remains on the host and no container with the run's label exists

#### Scenario: CPU stays within quota and an over-time entry is terminated
- **WHEN** an approved probe entry spins four threads for longer than `limits.wall_seconds`
- **THEN** its measured CPU seconds stay within `limits.cpus` × wall seconds plus 10%
- **AND** the container is killed at the wall-time limit, the status is `timeout` and there is no score

#### Scenario: The memory ceiling terminates an over-limit entry without a score
- **WHEN** an approved probe entry allocates memory beyond `limits.memory`
- **THEN** the container is killed by the memory cap, the status is `limit` with reason memory, and there is no score

### Requirement: One validated result per unit
Inside the container a trusted collector SHALL first end every other process in the container, then open only `/out/result.json` without following links or blocking, and SHALL pass it on only if the opened file is a regular file with one link and at most `limits.result_bytes`. Outside, the launcher SHALL cap the result stream at `limits.result_bytes` and the log stream at `limits.log_bytes` before parsing anything, killing the container one byte over. A result SHALL be valid only if it is UTF-8 JSON with no duplicate keys and no non-finite number, one object with exactly `day` and `candidates`, `day` equal to the unit name and `candidates` a list; each candidate SHALL have exactly `frames`, `xy` and `score`, with `frames` a non-empty increasing list of distinct integers within the unit's frames, `xy` one pair of finite in-bounds numbers per frame and `score` a finite number. An empty list SHALL be valid. A failure reason SHALL be a code from a fixed list with a schema path, never text taken from the entry's output. Entry logs and hidden candidates SHALL stay in the runner's private folder.

#### Scenario: Flooding the result or either log stream hits the byte cap before parsing
- **WHEN** three approved probe entries write, respectively, a result of `limits.result_bytes` + 1 bytes, an endless stdout, and an endless stderr
- **THEN** each run ends with status `limit` and a reason naming the result or log cap, without the parser being called
- **AND** no more than the cap plus one byte of any stream was read

#### Scenario: A linked file, invalid schema or truncated result yields no score
- **WHEN** a unit's result is a symbolic link to a valid result, a named pipe, a hard link to another file in `/out`, a result with an unknown field, a result whose `xy` is one pair short, a result with `NaN`, and a result cut off mid-object
- **THEN** each gives status `invalid` with a reason code and no score, without waiting for the wall-time limit
- **AND** the unknown field's name appears nowhere in the record

### Requirement: Score outside the container
After the run's containers are removed, the scorer SHALL first set aside every candidate with at least the overlay rule's positions near one known-object track in the same frames; a set-aside candidate SHALL neither recover a plant nor count as a candidate. A plant SHALL be recovered when at least one remaining candidate has at least min(5, length − 1) positions within the match tolerance of it in the same frames, and SHALL count once. The score SHALL be R − λ × (C ÷ U), where R is the plants recovered over all units, C the remaining candidates over all units and U the number of units, plant-free units included. The scorer SHALL report recoveries with their denominators by brightness, length, speed and curvature bin. The scorer SHALL use the Python standard library only.

#### Scenario: Empty output candidates score correctly on a plant-free unit
- **GIVEN** a dummy key with one planted unit of 4 plants and one plant-free unit
- **WHEN** the entry recovers 2 plants with 3 candidates on the planted unit and returns an empty list on the plant-free unit
- **THEN** the score is 2 − 0.5 × 3 ÷ 2 = 1.25 and the plant-free unit is valid

#### Scenario: Duplicate plant matches earn one recovery and each incurs the candidate cost
- **GIVEN** a planted unit with one plant
- **WHEN** three candidates each match that plant
- **THEN** the plant counts as one recovery and all three candidates count, so a one-unit score is 1 − 0.5 × 3 = −0.5

#### Scenario: A candidate on a known object is neither a recovery nor a charge
- **GIVEN** a unit whose key has one plant and one overlay track at least 15 px from it
- **WHEN** the entry returns one candidate on the overlay track and one on the plant
- **THEN** one candidate is set aside, the plant is recovered, and the score is 1 − 0.5 × 1 = 0.5

### Requirement: A challenger replaces the champion only on a bootstrap win
When a champion's validated candidates exist on the same set, the scorer SHALL compute a paired bootstrap over units with the resample count, seed and interval in `kit.json`, drawing unit indices with replacement from one standard-library generator and taking the bound at probability p as the zero-based element ceil(p × resamples) − 1 of the sorted differences. The challenger SHALL replace the champion only if the lower bound of the score-difference interval is above zero; otherwise the record SHALL say `retains`. With no champion it SHALL say `no_champion`.

#### Scenario: An inconclusive bootstrap retains the champion
- **GIVEN** a fixture set on which a challenger scores higher than the champion but the interval's lower bound is at or below zero
- **WHEN** the challenger is scored against the champion
- **THEN** the record's bootstrap conclusion is `retains`, with the resample count, seed and both bounds, the lower bound being the sorted difference at zero-based index 249 of 10,000
- **AND** repeating the computation gives the same bounds
- **AND** on a fixture set where the challenger wins every resample the conclusion is `replaces`

### Requirement: Result record and replay
Every scored or failed entry SHALL get one `result.v1` record with status, reason, kit name and `kit.sha256`, scorer commit, entry SHA-256, review record digest with model and version, trusted and entry image ids, `set.sha256`, limits, unit and plant counts, recovered, candidates, set-aside candidates, score, bins, the digest of the validated candidates, the bootstrap conclusion, a `measured` block and the run time. Fields that a status cannot have SHALL be null. Recorded numbers SHALL be rounded to four decimals. The record SHALL stay in private storage; only the public subset named in the design SHALL leave it. Replay SHALL work offline from a clean clone at the record's scorer commit and the private store alone, after clean-up, in two steps. The entry step SHALL run as the runner account on copies of the non-secret files only, SHALL refuse to start while the private drive is mounted or any container is left, and SHALL rerun every unit in fresh containers with the drive check on. The scoring step SHALL run no container, SHALL refuse if any digest or image id differs, and SHALL re-score the stored output and compare every field except `measured` and the run time, naming any field that differs.

#### Scenario: Replaying the frozen fixture reproduces its score and safe result fields
- **GIVEN** the public fixture's units, entry, dummy key and expected record
- **WHEN** the fixture is replayed in two steps: the entry re-run from staged copies with the private drive absent, then scoring and comparison
- **THEN** every field of the expected record equals the replayed one, the scorer commit, image ids, `measured` and the run time being bound at invocation rather than stored in the fixture
- **AND** re-scoring the saved candidates without a container runtime gives the same score and candidates digest
- **AND** the staged copies hold no key, seed or record, and the entry step refuses to start, before loading any image, while the private drive is mounted or its UUID is all zeros
